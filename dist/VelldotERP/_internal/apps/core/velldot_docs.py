"""Structured customer documentation shared by the web guide and exports."""

IMPLEMENTATION_PHASES = [
    {
        "title": "01. Discovery and scope",
        "outcome": "An approved scope, accountable owners and a measurable definition of success.",
        "owner": "Customer sponsor and implementation lead",
        "steps": [
            "Name the executive sponsor, workspace owner, module owners, data owners and operational approvers.",
            "Map current processes, source applications, legal entities, locations, user groups and reporting deadlines.",
            "Select only the Velldot modules required for the first launch; identify later phases separately.",
            "Record expected active users, identity sources, data sensitivity, retention rules and integration dependencies.",
            "Agree measurable outcomes such as close time, stock accuracy, approval lead time or signature deployment coverage.",
        ],
        "exit": [
            "Signed scope and module list.",
            "Decision log with named approvers and unresolved risks.",
            "Baseline measures and acceptance criteria.",
        ],
    },
    {
        "title": "02. Workspace and subscription",
        "outcome": "A trial or paid tenant with a confirmed owner, modules and working sign-in.",
        "owner": "Workspace owner and Velldot administrator",
        "steps": [
            "Register the organization and verify the owner email and contact details.",
            "Sign in at the Velldot platform URL supplied for the deployment; the tenant is selected from the signed-in user's workspace membership.",
            "Confirm the tenant company name, region, currency, timezone and licensed modules in Billing & Plan.",
            "During trial, keep using the platform address. The tenant slug is an identifier, not an automatic subdomain.",
            "After a paid subscription is active, an owner may claim a custom domain, publish its DNS verification record and complete verification.",
        ],
        "exit": [
            "Owner can sign in and reaches a licensed workspace route.",
            "Module entitlements match the signed scope.",
            "Trial/paid status, renewal date and billing contacts are recorded.",
        ],
    },
    {
        "title": "03. Governance and security",
        "outcome": "Access, responsibility and recovery controls are agreed before importing live data.",
        "owner": "Workspace owner, security lead and module owners",
        "steps": [
            "Create named accounts for people; avoid shared administrator credentials.",
            "Assign a primary role and only the additional module roles each person needs.",
            "Test allowed and denied access for a workspace administrator, module operator, approver and read-only user.",
            "Enable MFA and configure SSO only after the identity provider, redirect URLs and recovery owner are confirmed.",
            "Document joiner, mover, leaver, emergency-access, incident and support-escalation procedures.",
        ],
        "exit": [
            "Role and access matrix approved by module owners.",
            "MFA, account recovery and administrator succession tested.",
            "Access review cadence and evidence owner recorded.",
        ],
    },
    {
        "title": "04. Configuration and reference data",
        "outcome": "Each licensed module is configured and validated against approved business rules.",
        "owner": "Module owners and implementation lead",
        "steps": [
            "Set company identity, currency, timezone, document branding and organization contact details.",
            "Configure module-specific identifiers, approval thresholds, policies, templates, tax treatment and notification routes.",
            "Use realistic test records to validate normal, exception, approval, rejection and correction paths.",
            "Review integrations, provider scopes, credential storage, callback routes, test evidence and revocation owners.",
            "Freeze configuration changes before the production import rehearsal.",
        ],
        "exit": [
            "Configuration decisions and change owners recorded.",
            "Module owners approve representative test scenarios.",
            "Integration errors have a monitored queue and named resolver.",
        ],
    },
    {
        "title": "05. Data preparation and migration",
        "outcome": "Production data is clean, traceable, reconciled and accepted by its business owner.",
        "owner": "Data owner and module owner",
        "steps": [
            "Inventory source tables, file formats, owners, volumes, history requirements and lawful-use basis.",
            "Define stable unique identifiers and mapping rules before transformation.",
            "Remove duplicates, resolve missing required values, normalize dates, currencies, codes and inactive records.",
            "Import a representative sample first; compare counts, totals, relationships and exception samples.",
            "Repeat the import rehearsal, record rejected rows, reconcile opening balances and obtain written data-owner approval.",
        ],
        "exit": [
            "Source-to-target mapping and approved import file are retained.",
            "Record counts and financial/stock totals reconcile to source evidence.",
            "Rejected rows are resolved or formally accepted with an owner.",
        ],
    },
    {
        "title": "06. UAT, training and cutover",
        "outcome": "Users can complete their work and the business is ready to switch over.",
        "owner": "Customer sponsor, module owners and training lead",
        "steps": [
            "Run end-to-end tests with production-like roles and test data.",
            "Train administrators and module leads first, then role-based end users using their own routine scenarios.",
            "Record test result, evidence, defect severity, workaround, retest result and approver.",
            "Agree a cutover window, data freeze, final import, reconciliation, communications and rollback decision point.",
            "Obtain formal sponsor sign-off; unresolved critical defects block launch.",
        ],
        "exit": [
            "Critical and high-severity defects are closed or have approved mitigations.",
            "Training attendance and completion evidence is recorded.",
            "Cutover and rollback decisions have named decision-makers.",
        ],
    },
    {
        "title": "07. Go-live and continuous improvement",
        "outcome": "A supported launch with monitored adoption, security and operational performance.",
        "owner": "Workspace owner and service lead",
        "steps": [
            "Confirm accounts, entitlements, imports, integrations, backups, support contacts and service hours.",
            "Run the first live transactions with module owners available to validate results.",
            "Review errors, queues, access requests and adoption daily during hypercare.",
            "Reconcile key reports and totals at the first operational close.",
            "At the agreed review, close hypercare, assign improvements and review active users against the edition.",
        ],
        "exit": [
            "Business sponsor accepts service and outstanding items have owners and dates.",
            "Support and recovery procedures have been exercised.",
            "Post-launch review and next-phase backlog are approved.",
        ],
    },
]

PRODUCT_SETTINGS = [
    {
        "scope": "Workspace identity",
        "owner": "Workspace owner",
        "procedure": [
            "Confirm legal/display name, contact details, logo, currency and timezone.",
            "Preview generated invoices, quotes, receipts, email signatures and public cards.",
            "Document who can approve future changes to customer-facing identity.",
        ],
        "control": "Workspace profile changes must not be used to grant access or bypass a module license.",
    },
    {
        "scope": "Users, seats and roles",
        "owner": "Workspace owner and module administrators",
        "procedure": [
            "Invite users with named business email addresses and verify membership status.",
            "Select only primary and additional roles that match licensed modules and job duties.",
            "Test permissions, approval limits and separation of duties with representative accounts.",
            "Disable membership promptly when access is no longer required; review active-user seat counts.",
        ],
        "control": "A role cannot grant access to an unlicensed module; review privileged accounts at least quarterly.",
    },
    {
        "scope": "Billing and licenses",
        "owner": "Workspace owner",
        "procedure": [
            "Confirm edition, included modules, billing cycle, active-user count and renewal date.",
            "Review pending payments and confirm the receipt/activation status in Billing & Plan.",
            "Request added module capacity through the approved Cloud Admin or sales process.",
        ],
        "control": "Only the platform's authorized billing process changes a tenant to an active paid subscription.",
    },
    {
        "scope": "Mail and notifications",
        "owner": "Workspace owner and module administrator",
        "procedure": [
            "Configure the platform mail server as the sender for a single-module workspace.",
            "When multiple modules are licensed, create only the module-specific sender identities required.",
            "Test delivery, reply address, SPF/DKIM alignment, bounce handling and notification ownership.",
        ],
        "control": "Store credentials as secrets, restrict access and rotate or revoke them after personnel changes.",
    },
    {
        "scope": "Module configuration",
        "owner": "Named owner for each licensed module",
        "procedure": [
            "Use the module manual to identify required reference data, policy decisions and approval paths.",
            "Assign module roles and verify settings are visible only to users with the needed authority.",
            "Record configuration decisions and validate changes in a test scenario before production use.",
        ],
        "control": "Do not configure or expose settings for modules the tenant has not licensed.",
    },
    {
        "scope": "Integrations and domains",
        "owner": "Integration owner and workspace owner",
        "procedure": [
            "Record provider, data exchanged, purpose, scopes, credentials owner, callback and failure handling.",
            "Test with minimum required scopes and a non-production account where supported.",
            "Use the Velldot platform hostname during trial; custom-domain activation requires an active paid subscription.",
            "For a paid custom domain, prove DNS ownership and test HTTPS, sign-in, redirects and recovery.",
        ],
        "control": "A custom hostname is not enabled by merely setting a DNS alias; verification and an active paid subscription are required.",
    },
    {
        "scope": "Security and continuity",
        "owner": "Security lead and workspace owner",
        "procedure": [
            "Set MFA/SSO and emergency account procedures; test recovery without disabling normal controls.",
            "Review audit activity, active accounts, mailbox connections and integration secrets.",
            "Confirm backup scope, retention, restore owner and a scheduled restoration test.",
            "Document incident severity, contact sequence, evidence handling and customer communications.",
        ],
        "control": "A backup is not considered recoverable until a restore has been tested and documented.",
    },
]

MODULE_MANUALS = [
    {
        "name": "Projects",
        "purpose": "Plan portfolios and delivery work, manage tasks, tenders, approvals, expenses, time and handovers.",
        "roles": "Workspace administrator; project manager; project member; approver; read-only project viewer.",
        "prerequisites": [
            "Approve project numbering, portfolio structure, project types, currencies and lifecycle states.",
            "Name project owners, approvers, cost owners and escalation contacts.",
            "Agree required fields for scope, dates, budget, milestones, risks, customer and handover.",
        ],
        "configure": [
            "Create portfolios and project categories that reflect the reporting structure.",
            "Set numbering and mandatory fields; test uniqueness and document outputs.",
            "Define task states, milestone rules, approval chains, expense limits and change-request workflow.",
            "Map users to project teams and assign least-privilege project roles.",
            "Load only approved open projects; validate owners, dates, budgets, tasks and attachments.",
        ],
        "workflow": [
            "Create a project from an approved scope and assign its owner, sponsor and delivery team.",
            "Break scope into milestones, tasks, dependencies and measurable acceptance criteria.",
            "Update status, actual dates, risks, issues, decisions and next actions as work progresses.",
            "Submit time or expenses against the correct project and route exceptions for approval.",
            "Submit changes for approval before revising baseline cost, schedule or scope; record handover and acceptance.",
        ],
        "controls": [
            "Review overdue milestones, ownerless tasks, stale risks and blocked dependencies weekly.",
            "Compare forecast and actual cost/time with the approved baseline; explain material variance.",
            "Retain approval evidence for scope, budget, expense, tender and change decisions.",
            "Close only after deliverables, customer acceptance, financial close and handover are recorded.",
        ],
        "troubleshooting": [
            "If a task is not visible, check tenant membership, project team assignment, project status and role scope.",
            "If an approval is stuck, verify the configured approver is active and has the required permission.",
            "If reports differ, check date range, status filters, currency and whether time/expense entries were approved.",
        ],
        "acceptance": [
            "A manager can create and assign a project while an unrelated user is denied.",
            "A test change follows the approval path and updates the project only after approval.",
            "A project can be reconciled from baseline to actuals and closed with evidence.",
        ],
    },
    {
        "name": "Finance",
        "purpose": "Maintain accounts, journals, ledgers, receivables, invoices, reconciliation and financial reports.",
        "roles": "Finance administrator; preparer; journal approver; receivables officer; read-only finance viewer.",
        "prerequisites": [
            "Approve legal entity, base currency, fiscal year, accounting basis and tax treatment.",
            "Obtain the approved chart of accounts, opening balances and reconciliation evidence.",
            "Define journal, invoice and credit-note numbering and who may post or reverse entries.",
        ],
        "configure": [
            "Set company identity, default currency, fiscal periods, tax rates and document sequences.",
            "Create or verify the chart of accounts and map operational modules to the correct accounts.",
            "Load opening balances with date, source, account mapping and balancing evidence.",
            "Configure invoice terms, payment channels, approval limits and optional tax integrations.",
            "Create separated preparer/approver roles and test period close and correction procedures.",
        ],
        "workflow": [
            "Review the source document and counterparty before creating a journal, invoice or receipt.",
            "Validate account, date, tax, currency, reference and supporting evidence.",
            "Submit controlled transactions to an independent approver; post only after approval.",
            "Record payment allocation and reconcile bank/cash activity against source evidence.",
            "Review trial balance and financial reports at each close; lock/restrict closed periods according to policy.",
        ],
        "controls": [
            "Never use journal entries as a substitute for correcting the originating transaction where a source workflow exists.",
            "Separate master-data changes, preparation, approval and payment release where staffing allows.",
            "Review aged receivables/payables, suspense accounts, duplicate references and unreconciled balances.",
            "Preserve reversal links and explanations; do not silently overwrite posted accounting history.",
        ],
        "troubleshooting": [
            "If a balance is unexpected, reconcile the source ledger, date range, account mapping and opening balance.",
            "If posting is blocked, check period status, required fields, account validity and approval state.",
            "If tax output differs, validate tax code, transaction date, currency and integration configuration before resubmission.",
        ],
        "acceptance": [
            "Opening debits and credits reconcile to the signed source schedule.",
            "A prepared journal cannot be posted by an unauthorized preparer.",
            "A sample invoice, receipt, reconciliation and period report agree to source evidence.",
        ],
    },
    {
        "name": "Procurement",
        "purpose": "Control supplier records, requests, quotations, purchase orders, receipts, bills and payments.",
        "roles": "Procurement administrator; requester; buyer; approver; receiving clerk; accounts-payable reviewer.",
        "prerequisites": [
            "Approve supplier onboarding, sourcing thresholds, approval limits and conflict declarations.",
            "Define purchase-order sequence, delivery locations, receiving tolerances and invoice matching rules.",
            "Agree who can create suppliers, approve commitments, receive stock and release payment.",
        ],
        "configure": [
            "Load verified supplier names, tax identifiers, contacts, payment terms and bank-change controls.",
            "Set purchasing categories, request requirements, quote count rules and approval thresholds.",
            "Configure order numbering, delivery addresses, partial receipt rules and cancellation reasons.",
            "Define matching of purchase order, goods receipt and supplier bill, including exception ownership.",
            "Test supplier changes and approval segregation using distinct requester, approver and receiver accounts.",
        ],
        "workflow": [
            "Raise a request with business justification, specification, budget and required delivery date.",
            "Compare quotations on like-for-like scope; document selection and exceptions.",
            "Obtain approval before issuing the purchase order or making a commitment.",
            "Receive goods/services against the approved order; record quantities, condition, date and discrepancies.",
            "Match supplier bill to order and receipt, resolve variances, then submit for payment approval.",
        ],
        "controls": [
            "Review supplier master changes, duplicate suppliers, bank changes and emergency purchases.",
            "Track open orders, partial receipts, price variance, unbilled receipts and overdue delivery.",
            "Do not approve an invoice solely because a purchase order exists; match delivery evidence.",
            "Retain quotations, selection rationale, approvals, receipt and invoice evidence.",
        ],
        "troubleshooting": [
            "If bill matching fails, compare item, quantity, unit, tax, currency, order and receipt references.",
            "If a requester cannot submit, check supplier/category requirements, budget fields and their assigned role.",
            "If payment is blocked, confirm bill approval, bank details verification, payment permissions and due status.",
        ],
        "acceptance": [
            "A request cannot bypass its configured commitment approval.",
            "Partial receipt and a bill mismatch produce a traceable exception.",
            "A matched invoice can be traced from supplier to request, order, receipt and payment.",
        ],
    },
    {
        "name": "Human Resources",
        "purpose": "Manage people records, recruitment, departments, attendance, leave, payroll, performance and training.",
        "roles": "HR administrator; recruiter; HR officer; payroll preparer; payroll approver; manager; employee self-service.",
        "prerequisites": [
            "Approve HR data classification, lawful access, retention and employee self-service boundaries.",
            "Define departments, positions, managers, employment types, work calendars and payroll periods.",
            "Approve leave policies, attendance exceptions, payroll deductions and approval delegation.",
        ],
        "configure": [
            "Create department, position and employment-type reference values with accountable owners.",
            "Set leave types, accrual/entitlement rules, holiday calendar, approvers and evidence requirements.",
            "Set attendance rules, work schedules, rounding and correction approvals.",
            "Configure payroll components, statutory/tax treatment and preparer/approver separation.",
            "Assign restricted access to personal, performance and payroll data; test employee self-service boundaries.",
        ],
        "workflow": [
            "Create a person record only after verifying identity, required fields and approved source documents.",
            "Assign department, position, manager, work location and employment state.",
            "Process recruitment through approved stages; retain decisions and candidate access restrictions.",
            "Review leave and attendance requests against policy, then route exceptions to the authorized approver.",
            "Prepare payroll, reconcile inputs and totals, obtain independent approval, then publish payslips securely.",
        ],
        "controls": [
            "Restrict payroll and personal data to explicitly authorized roles; review access after job changes.",
            "Reconcile payroll totals to approved inputs and accounting outputs before finalization.",
            "Record the reason, approver and evidence for manual corrections and retroactive changes.",
            "Use employment status and approved offboarding to revoke workspace access and connected signatures.",
        ],
        "troubleshooting": [
            "If a person is missing from a workflow, check active employment status, department, manager and effective dates.",
            "If payroll totals differ, compare period inputs, allowances/deductions, currency, rounding and approval state.",
            "If leave balance is wrong, review policy assignment, accrual dates, prior adjustments and approved requests.",
        ],
        "acceptance": [
            "An employee sees only their permitted self-service records, not another employee's private data.",
            "Payroll preparation and approval are performed by separate authorized accounts.",
            "A leave request, attendance correction and employee offboarding follow documented approvals.",
        ],
    },
    {
        "name": "Inventory",
        "purpose": "Track products, categories, locations, stock movement, transfer, adjustment and valuation.",
        "roles": "Inventory administrator; stock controller; receiving clerk; store operator; inventory viewer.",
        "prerequisites": [
            "Approve stock item identifiers, units of measure, locations and negative-stock policy.",
            "Choose the valuation method and define how opening quantities and costs will be evidenced.",
            "Name stock custodians, count approvers and adjustment reviewers.",
        ],
        "configure": [
            "Create categories, product codes, units, locations and reorder thresholds.",
            "Set opening balances by item, location, quantity, unit cost, date and source document.",
            "Configure transfer and adjustment reasons, approval requirements and movement references.",
            "Link inventory to purchasing, sales, POS or finance only where those modules are licensed and configured.",
            "Test receipt, issue, transfer, count correction and low-stock reporting with representative users.",
        ],
        "workflow": [
            "Receive stock against an approved source document and verify item, quantity, condition and location.",
            "Record issues against the correct operational reference and destination.",
            "Use a transfer for stock moved between locations; confirm both source and destination quantities.",
            "Perform a physical count, investigate variance and submit an approved adjustment with evidence.",
            "Review stock level and valuation reports at the agreed operational and financial close.",
        ],
        "controls": [
            "Separate custody, adjustment approval and periodic physical count where possible.",
            "Investigate negative stock, stale items, repeated adjustments and unusual movement sequences.",
            "Reconcile received, issued, transferred and adjusted quantities to source documents.",
            "Review product master changes and inactive items before reporting periods close.",
        ],
        "troubleshooting": [
            "If quantity is wrong, trace the movement ledger by item, location, date and source reference.",
            "If a transfer is incomplete, confirm destination acceptance and any in-transit state.",
            "If valuation differs, verify opening cost, valuation policy, currency and movement effective dates.",
        ],
        "acceptance": [
            "Opening quantities and values reconcile to the approved inventory schedule.",
            "A transfer changes the correct source and destination stock once only.",
            "An adjustment requires an explanation and is visible in the movement history.",
        ],
    },
    {
        "name": "Sales & CRM",
        "purpose": "Maintain customers, sales pipeline, activities, quotations and sales reporting.",
        "roles": "Sales administrator; sales representative; sales manager; quote approver; read-only sales analyst.",
        "prerequisites": [
            "Agree customer and contact ownership, duplicate matching fields, lead sources and pipeline stages.",
            "Approve quote sequence, currency, validity, tax, discount thresholds and approval routing.",
            "Define who may export customer data or change customer identity and credit details.",
        ],
        "configure": [
            "Create stages and required transition fields that reflect the actual sales process.",
            "Set lead-source taxonomy, activity types, forecast dates and next-action requirements.",
            "Configure quote numbering, templates, validity, tax, discounts and approval limits.",
            "Import deduplicated customers using stable identifiers; validate contacts and ownership.",
            "Assign users to teams and test quote approval and customer-export permissions.",
        ],
        "workflow": [
            "Capture an enquiry with source, organization, contact, need, owner and consent context.",
            "Qualify fit, decision process, timing, value and next action before advancing the opportunity.",
            "Record meaningful calls, meetings and decisions against the correct customer/opportunity.",
            "Prepare a quote from approved scope and pricing; route discounts or exceptions for approval.",
            "Record accepted, declined or deferred outcome and hand over confirmed work to delivery/finance.",
        ],
        "controls": [
            "Review stale opportunities, overdue actions, duplicates and stage aging weekly.",
            "Require approval for discounts, non-standard terms and material scope changes.",
            "Protect exports and customer data; remove access when a representative changes role.",
            "Reconcile forecast changes to customer evidence rather than optimism.",
        ],
        "troubleshooting": [
            "If a lead is not in the expected list, check owner, stage, date range and visibility permissions.",
            "If a quote total differs, verify quantity, discount, tax, currency and approved price inputs.",
            "If a duplicate appears, identify the source record and merge/update using the approved master-data rule.",
        ],
        "acceptance": [
            "A sales representative can manage assigned records but cannot approve their own restricted discount.",
            "A quote can be traced to customer, scope, approval, version and outcome.",
            "Pipeline totals reconcile to the selected stage, owner, currency and date filters.",
        ],
    },
    {
        "name": "Helpdesk & SLA",
        "purpose": "Handle customer support tickets, service targets, contracts, maintenance and escalation.",
        "roles": "Service administrator; service desk agent; resolver; SLA manager; customer requester.",
        "prerequisites": [
            "Define support hours, holidays, priority, impact, urgency, categories and customer entitlements.",
            "Approve response/resolution targets, escalation paths, reassignment rules and closure evidence.",
            "Confirm customer contacts, service contracts, covered assets and renewal owner.",
        ],
        "configure": [
            "Create ticket categories, queues, assignment rules and required intake fields.",
            "Configure priority matrix, service hours, pause conditions, first response and resolution targets.",
            "Define escalation contacts and test notifications using non-production recipients.",
            "Load active customer/contract details and link covered services or assets.",
            "Assign agent and manager roles; test customer-visible fields and internal notes separately.",
        ],
        "workflow": [
            "Log the request with customer, contact, impact, affected service, evidence and expected outcome.",
            "Classify and prioritize using the approved matrix; assign an accountable queue and owner.",
            "Acknowledge the customer, update work notes and status, and escalate before the target is missed.",
            "Record diagnosis, change, workaround and verification; obtain customer confirmation where required.",
            "Close with resolution category, cause, linked asset/contract and follow-up action if needed.",
        ],
        "controls": [
            "Review tickets near breach, unassigned work, reopened rate and repeat incidents each day.",
            "Verify contract coverage and SLA calendar before making service commitments.",
            "Keep internal notes separate from customer-facing updates and protect personal information.",
            "Review routing and escalation tests after service hours or organizational changes.",
        ],
        "troubleshooting": [
            "If SLA timing appears wrong, check priority, service calendar, pause state, timezone and contract.",
            "If notification was not received, check recipient, queue assignment, mail status and escalation rule.",
            "If external status is unavailable, verify allowed public fields and the ticket's external access token.",
        ],
        "acceptance": [
            "A ticket routes to the expected queue and records the correct response target.",
            "A test breach triggers the documented escalation with useful context.",
            "A customer sees approved updates only and cannot access another customer's ticket.",
        ],
    },
    {
        "name": "Asset Management",
        "purpose": "Track organizational equipment, custody, lifecycle, maintenance, depreciation and discovery agents.",
        "roles": "Asset administrator; custodian; service technician; asset approver; read-only auditor.",
        "prerequisites": [
            "Approve asset tag format, categories, locations, lifecycle states, custodian and disposal evidence.",
            "Define depreciation assumptions, maintenance schedules and financial reconciliation owner.",
            "If endpoint discovery is used, approve agent purpose, scope, network access, key rotation and data retention.",
        ],
        "configure": [
            "Create categories, locations, lifecycle states, tag numbering and required acquisition fields.",
            "Set assignment, transfer, maintenance, write-off and disposal procedures with approval rules.",
            "Configure useful life and depreciation policy only after finance approval.",
            "For discovery, issue narrowly scoped credentials, test a pilot device and monitor agent health.",
            "Load the fixed-asset register and reconcile tags, cost, dates, location and custodian.",
        ],
        "workflow": [
            "Register an asset from an approved acquisition with unique tag, serial, cost and supporting evidence.",
            "Assign it to a named custodian/location and record acceptance.",
            "Record transfer, repair, maintenance or status change with date, reason and evidence.",
            "Review depreciation and asset condition with finance and operations before period close.",
            "Approve disposal/write-off, revoke any related credentials and retain the final disposition record.",
        ],
        "controls": [
            "Reconcile a periodic physical sample to the register and investigate missing, duplicate or untagged items.",
            "Restrict endpoint agent tokens, monitor enrollment and rotate credentials after suspected exposure.",
            "Require approval for custody changes, useful-life changes and disposals.",
            "Protect device inventory and serial data from unauthorized exports.",
        ],
        "troubleshooting": [
            "If a device is not discovered, verify agent installation, network reachability, token scope and last-seen time.",
            "If depreciation differs, verify cost, in-service date, useful life, method and period.",
            "If an asset appears in the wrong location, trace custody events and reconcile with the physical sign-off.",
        ],
        "acceptance": [
            "A sample asset can be traced from acquisition through custody, maintenance and disposal.",
            "An unauthorized user cannot change a custodian or approve a write-off.",
            "A pilot agent reports only approved data and can be disabled/revoked.",
        ],
    },
    {
        "name": "Point of Sale",
        "purpose": "Support checkout, cash sessions, cashier shifts, split tenders, receipts, refunds and reconciliation.",
        "roles": "POS administrator; cashier; shift supervisor; refund approver; read-only till reviewer.",
        "prerequisites": [
            "Approve locations, tills, cashier assignments, tax treatment, receipt content and tender types.",
            "Define float, over/short, refund, void, discount, offline and end-of-shift controls.",
            "Confirm whether stock and finance integrations are licensed, mapped and tested.",
        ],
        "configure": [
            "Set up the till and location, receipt identity, tax rules, allowed tenders and cash drawer process.",
            "Assign cashiers and supervisors; set discount/refund limits and independent approval.",
            "Configure product lookup, price, barcode and inventory mapping if enabled.",
            "Test split payment, failed payment, partial refund, void and duplicate-submit protection.",
            "Run a controlled test shift and reconcile receipts, tender totals and inventory/ledger effects.",
        ],
        "workflow": [
            "Open a shift with the assigned cashier, verified till and counted opening float.",
            "Add the correct items, quantities, approved discounts and taxes; confirm the customer total.",
            "Record each tender against its actual method and wait for a confirmed result before completion.",
            "Issue the receipt and handle return/refund under the approved supervisor process.",
            "Close the shift, count cash, compare tender and expected totals, explain variances and submit for review.",
        ],
        "controls": [
            "Require supervisor approval for refunds, voids, exceptional discounts and cash variances.",
            "Do not share cashier logins; reconcile each shift to the cashier and till.",
            "Review duplicate receipts, repeated refunds, failed payments and out-of-sequence transactions.",
            "Keep inventory and finance mapping changes controlled and tested outside live trading.",
        ],
        "troubleshooting": [
            "If a sale is pending, check payment status before retrying to avoid a duplicate charge.",
            "If the till cannot open, check user assignment, prior shift closure and terminal configuration.",
            "If totals differ, reconcile transaction list by tender, void/refund, tax and shift boundary.",
        ],
        "acceptance": [
            "A cashier can complete a sale but cannot approve their own restricted refund.",
            "Shift totals reconcile for cash, card and mobile payment methods.",
            "A duplicate/failed payment can be identified and resolved without an untracked second sale.",
        ],
    },
    {
        "name": "Signatures & Digital Cards",
        "purpose": "Manage branded email signatures, public employee cards, QR links, banners, wallet passes and mailbox deployment.",
        "roles": "Signature administrator; brand approver; HR data owner; mailbox administrator; employee.",
        "prerequisites": [
            "Approve published fields, employee consent/privacy rules, card visibility, brand artwork and campaign owner.",
            "Confirm whether the tenant licenses Velldot HR; native employee lookup uses only the same tenant's HR records.",
            "Choose Google Workspace or Microsoft 365 connection and review its requested provider scopes.",
            "Set the public card/signature base URL and verify HTTPS and DNS for the workspace deployment.",
        ],
        "configure": [
            "Create a default signature template with approved name, role, contact, logo, legal text and accessible links.",
            "Set card privacy, QR destination, campaign banner dates and employee offboarding behavior.",
            "If HR is licensed, map only approved fields such as name, work email, phone, title and department.",
            "Connect a provider using an authorized tenant administrator; record consent, account, scopes and revocation owner.",
            "Test preview, delivery, retry and disable behavior with a small pilot group before broad activation.",
        ],
        "workflow": [
            "Maintain employee source data in the licensed tenant HR module or enter approved records using the supported workflow.",
            "Choose active people, assign an approved template and campaign, then preview on desktop and mobile.",
            "Obtain brand/HR approval and activate the assignment for the intended mailbox.",
            "Review deployment queue status and provider result; retry only after checking for duplicate or stale jobs.",
            "On tracked HR changes, process the signature refresh queue; on leaver status, disable cards/assignments and verify public access is removed.",
        ],
        "controls": [
            "Publish only approved employee fields and do not expose payroll, leave or other unrelated HR data in Signatures.",
            "Scope provider permissions to deployment needs and revoke mailbox connections when no longer required.",
            "Set campaign start/end dates; expire old offers, links and legal statements.",
            "Review public-card access, audit trail, failed delivery queue and offboarding evidence.",
        ],
        "troubleshooting": [
            "If an employee is missing, check HR license, active status, tenant, work email and field mapping.",
            "If deployment fails, review provider consent, mailbox permission, queue error and callback/bridge configuration.",
            "If an old signature remains, confirm latest queued job, provider synchronization delay and mailbox cache before retrying.",
        ],
        "acceptance": [
            "A pilot employee record renders only the approved fields and correct brand assets.",
            "A mailbox deployment succeeds and its status is visible to an authorized administrator.",
            "A tracked HR change refreshes the signature and an offboarded employee's public card is disabled.",
        ],
    },
]

MARKETING_PLAYBOOK = [
    {
        "title": "Positioning",
        "detail": "Position Velldot as an organization-owned modular workspace: customers select an edition, use the modules included in that edition, and manage their users and licenses in Velldot Cloud. Lead with the operational problem and verifiable workflow, not a feature-count claim.",
    },
    {
        "title": "Campaign brief",
        "detail": "For every campaign, record audience, customer problem, one primary promise, evidence, CTA, owner, budget, channels, dates, approvals, landing page, tracking tags and success threshold before publishing.",
    },
    {
        "title": "Content and creative",
        "detail": "Use current product screenshots or clearly labeled illustrations. Keep claims factual, readable on mobile and consistent with available modules, supported integrations and edition terms. Provide alt text and a text equivalent for image-only information.",
    },
    {
        "title": "Email-signature campaigns",
        "detail": "Set campaign audience, banner owner, destination, start/end dates, brand approval and measure. Preview a representative signature, confirm links, activate only approved assignments, then retire the banner at expiry and review clicks against the campaign objective.",
    },
    {
        "title": "Measurement and optimization",
        "detail": "Measure qualified enquiries, attended discovery meetings, completed demos, proposals, conversion, acquisition cost and time-to-close. Use a consistent attribution window and document source data; do not equate impressions with revenue.",
    },
    {
        "title": "Customer and privacy safeguards",
        "detail": "Use approved contact lists, honor consent and opt-out requests, limit tracking to the stated purpose, protect campaign exports and remove obsolete customer data under the retention policy.",
    },
]

SALES_PLAYBOOK = [
    "Discover outcomes, current process, pain points, timeline, locations, data sensitivity, active users, decision-makers and budget owner.",
    "Map needs to modules and edition boundaries; identify must-have launch capability separately from later phases.",
    "Qualify integration expectations against supported connectors. Native HR-to-Signatures uses same-tenant Velldot HR; third-party HR connectors must not be promised unless separately delivered and tested.",
    "Demonstrate an end-to-end scenario using sample data and least-privilege roles. Show an exception path, audit evidence and user hand-off.",
    "Propose the selected edition, included modules, active-user assumption, billing cycle, taxes, onboarding, exclusions, support and acceptance criteria.",
    "Confirm a written decision, technical prerequisites, data owner, implementation sponsor, commercial approval and hand-off meeting.",
]

PRICING_GUIDE = [
    "Public prices are displayed by edition, not as a separate module rate card.",
    "Edition price is expressed per active workspace user and billing period. The authoritative edition amount and included module list are shown on the current Velldot pricing page.",
    "Annual pricing, discounts, seat limits, taxes and promotional terms must be confirmed against the current edition card and customer agreement.",
    "The tenant's active workspace memberships are the operational seat count used by the current billing calculation; invited or disabled memberships are not counted as active seats.",
    "Add-on modules, custom integrations, implementation, data migration and support outside standard terms must be quoted explicitly rather than inferred from a module feature card.",
    "Before requesting payment, confirm edition, included modules, billing cycle, active users, renewal period, currency, taxes and any approved commercial exception.",
]

PRODUCT_FAQ = [
    {
        "question": "What address does a new trial tenant use?",
        "answer": "The deployment's main Velldot platform address, followed by the sign-in path. Tenant selection is associated with the user's workspace membership; a tenant slug does not create a subdomain by itself. The exact hostname depends on the production deployment's PUBLIC_BASE_URL/platform-domain configuration.",
    },
    {
        "question": "Can a trial add a company domain?",
        "answer": "No. Custom-domain claim, verification and activation require an active paid subscription. Use the Velldot platform address during a trial. A paid workspace owner can add a domain, publish the TXT proof and verify it.",
    },
    {
        "question": "Can I license modules individually from the public pricing page?",
        "answer": "The public page prices editions only. Module cards explain capabilities and show which modules each edition includes; they do not publish separate module prices.",
    },
    {
        "question": "Does Signatures integrate with any HR platform?",
        "answer": "The built-in HR integration uses employee records from the same Velldot tenant when both HR and Signatures are licensed. An external HR platform requires a separately implemented and validated connector.",
    },
]
