"""Process the signature delivery outbox.

Run this from cron or a worker every few minutes:

    python manage.py sync_signatures --limit 50

Tasks are queued automatically when HR data, a template or a campaign changes.
A deployment without a connected mailbox is recorded as a manual hand-off so
the employee page can offer copy-and-paste installation.
"""

from __future__ import annotations

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.core.tenancy import all_tenants_context, tenant_context
from apps.signatures.models import SignatureSyncTask
from apps.signatures.services import deploy_assignment, ensure_starter_content, refresh_wallet_passes

STUCK_AFTER = timedelta(minutes=30)
RETRY_AFTER = timedelta(minutes=15)
MAX_ATTEMPTS = 5


class Command(BaseCommand):
    help = "Deploy queued employee signatures and wallets to connected mailboxes."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50, help="Maximum tasks to process.")
        parser.add_argument(
            "--provider",
            choices=["microsoft", "google"],
            help="Only deliver through this provider when it is connected.",
        )
        parser.add_argument("--tenant", default="", help="Limit to one workspace slug.")
        parser.add_argument(
            "--seed",
            action="store_true",
            help="Create starter templates and wallet designs for each workspace first.",
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="Show what would run without delivering."
        )

    def handle(self, *args, **options):
        limit = max(1, min(int(options["limit"]), 500))
        provider = options.get("provider") or ""
        tenant_slug = (options.get("tenant") or "").strip()
        now = timezone.now()
        processed = succeeded = manual = failed = skipped = dry = 0

        with all_tenants_context():
            SignatureSyncTask.objects.filter(
                status="processing", created_at__lt=now - STUCK_AFTER
            ).update(status="pending")
            if options["seed"]:
                from apps.saas.models import Tenant

                tenants = Tenant.objects.all().order_by("id")
                if tenant_slug:
                    tenants = tenants.filter(slug=tenant_slug)
                for tenant in tenants:
                    with tenant_context(tenant):
                        ensure_starter_content()
                self.stdout.write(self.style.SUCCESS("Starter signature content ensured."))
            tasks = SignatureSyncTask.objects.filter(
                status="pending", available_at__lte=now
            ).select_related("tenant", "assignment__employee")
            if tenant_slug:
                tasks = tasks.filter(tenant__slug=tenant_slug)
            task_ids = list(tasks.order_by("available_at", "id").values_list("id", flat=True)[:limit])

        total = len(task_ids)
        if options["dry_run"]:
            self.stdout.write(f"{total} task(s) pending; dry run only.")
            return
        if not total:
            self.stdout.write("No signature tasks are ready.")
            return

        for task_id in task_ids:
            task = (
                SignatureSyncTask.objects.all_tenants()
                .select_related("tenant", "assignment__employee", "assignment__template")
                .filter(pk=task_id)
                .first()
            )
            if task is None:
                continue
            with tenant_context(task.tenant):
                task = SignatureSyncTask.objects.select_related(
                    "assignment__employee", "assignment__template"
                ).get(pk=task_id)
                if task.status != "pending":
                    continue
                task.status = "processing"
                task.attempts += 1
                task.save(update_fields=["status", "attempts"])
                assignment = task.assignment
                if assignment.signature_status != "active":
                    task.status = "skipped"
                    task.last_error = "The signature is no longer active."
                    task.processed_at = timezone.now()
                    task.save(update_fields=["status", "last_error", "processed_at"])
                    skipped += 1
                    self.stdout.write(f"SKIP  {assignment} (inactive)")
                    continue
                if task.attempts > MAX_ATTEMPTS:
                    task.status = "failed"
                    task.last_error = "Maximum delivery attempts reached."
                    task.processed_at = timezone.now()
                    task.save(update_fields=["status", "last_error", "processed_at"])
                    failed += 1
                    self.stdout.write(self.style.ERROR(f"FAIL  {assignment} (attempt limit)"))
                    continue
                deployment = deploy_assignment(
                    assignment,
                    actor_id=task.actor_id,
                    provider=provider,
                    base_url="",
                )
                processed += 1
                if deployment.status == "success":
                    task.status = "done"
                    task.last_error = ""
                    succeeded += 1
                    refresh_wallet_passes(assignment)
                    self.stdout.write(self.style.SUCCESS(f"OK    {assignment}"))
                elif deployment.status == "manual":
                    task.status = "done"
                    task.last_error = deployment.message
                    manual += 1
                    self.stdout.write(f"MANUAL {assignment}")
                else:
                    task.status = "failed"
                    task.last_error = (deployment.message or "Delivery failed")[:4000]
                    task.available_at = timezone.now() + RETRY_AFTER
                    failed += 1
                    self.stdout.write(self.style.ERROR(f"FAIL  {assignment}: {deployment.message[:160]}"))
                task.processed_at = timezone.now()
                task.save(
                    update_fields=[
                        "status",
                        "last_error",
                        "available_at",
                        "processed_at",
                    ]
                )

        summary = (
            f"{processed} processed: {succeeded} delivered, {manual} manual, "
            f"{failed} failed, {skipped} skipped."
        )
        self.stdout.write(self.style.SUCCESS(summary))
