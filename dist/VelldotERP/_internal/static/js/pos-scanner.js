/*
 * SORA POS scanner bridge.
 *
 * Barcode scanners usually identify as HID keyboards. This module supports:
 *  - WebHID scanners that expose a vendor collection;
 *  - WebUSB scanners with a bulk/interrupt IN endpoint;
 *  - a focus-independent keyboard wedge for scanners that type keystrokes.
 *
 * The wedge only reacts when keys arrive faster than 30 ms apart and a scan is
 * terminated with Enter, so normal keyboard use is left untouched. If the
 * first character of a scan leaked into a focused input before the burst was
 * recognised, the original value is restored before the scan is dispatched.
 */
(function (window, document) {
    "use strict";

    var config = {
        maxGapMs: 30,
        minLength: 3,
        onScan: null,
        onStatus: null
    };
    var wedge = { buffer: "", lastAt: 0, rapid: false, leak: null, timer: null };
    var hid = { device: null, buffer: "" };
    var usb = { device: null, endpoint: null, buffer: "", reading: false };

    function report(message, tone) {
        if (typeof config.onStatus === "function") {
            config.onStatus(message, tone || "idle");
        }
    }

    function emit(code, source) {
        var value = String(code || "").trim();
        if (!value) return;
        if (typeof config.onScan === "function") {
            config.onScan(value, source || "scanner");
        }
    }

    function resetWedge() {
        clearTimeout(wedge.timer);
        wedge.buffer = "";
        wedge.rapid = false;
        wedge.leak = null;
    }

    function captureLeak(target) {
        if (!target || !target.tagName) return null;
        var tag = target.tagName.toLowerCase();
        if (tag !== "input" && tag !== "textarea") return null;
        if (target.type === "checkbox" || target.type === "radio" || target.type === "submit") {
            return null;
        }
        return {
            element: target,
            value: target.value,
            start: target.selectionStart,
            end: target.selectionEnd
        };
    }

    function restoreLeak() {
        var leak = wedge.leak;
        if (!leak || !leak.element || !leak.element.isConnected) return;
        if (leak.element.value === leak.value) return;
        leak.element.value = leak.value;
        try {
            leak.element.setSelectionRange(leak.start, leak.end);
        } catch (error) {
            /* Some input types do not expose a selection range. */
        }
        leak.element.dispatchEvent(new Event("input", { bubbles: true }));
    }

    function keyText(event) {
        var key = event.key;
        if (key && key.length === 1) return key;
        if (key === "Unidentified" && typeof event.keyCode === "number") {
            if (event.keyCode >= 32 && event.keyCode <= 126) {
                return String.fromCharCode(event.keyCode);
            }
        }
        return "";
    }

    function onKeyDown(event) {
        if (event.defaultPrevented || event.isComposing) return;
        if (event.ctrlKey || event.metaKey || event.altKey) return;

        if (event.key === "Enter" || event.keyCode === 13) {
            if (wedge.rapid && wedge.buffer.length >= config.minLength) {
                event.preventDefault();
                event.stopPropagation();
                var code = wedge.buffer;
                restoreLeak();
                resetWedge();
                emit(code, "keyboard");
            } else {
                resetWedge();
            }
            return;
        }

        var key = keyText(event);
        if (!key) return;

        var now = (window.performance && performance.now) ? performance.now() : Date.now();
        var gap = now - wedge.lastAt;
        wedge.lastAt = now;

        if (gap > config.maxGapMs) {
            resetWedge();
            wedge.buffer = key;
            wedge.lastAt = now;
            wedge.leak = captureLeak(event.target);
            return;
        }

        if (!wedge.rapid) {
            wedge.rapid = true;
            if (!wedge.leak) wedge.leak = captureLeak(event.target);
        }
        wedge.buffer += key;
        event.preventDefault();
        event.stopPropagation();

        clearTimeout(wedge.timer);
        wedge.timer = setTimeout(function () {
            resetWedge();
        }, 120);
    }

    function hidBytes(data) {
        if (!data) return new Uint8Array(0);
        if (data instanceof Uint8Array) return data;
        if (data.buffer instanceof ArrayBuffer) return new Uint8Array(data.buffer);
        return new Uint8Array(0);
    }

    function consumeBytes(bytes, holder, source) {
        for (var index = 0; index < bytes.length; index += 1) {
            var byte = bytes[index];
            if (byte === 13 || byte === 10) {
                var code = holder.buffer;
                holder.buffer = "";
                if (code) emit(code, source);
            } else if (byte >= 32 && byte <= 126) {
                holder.buffer += String.fromCharCode(byte);
            }
        }
    }

    function onHidReport(event) {
        consumeBytes(hidBytes(event.data), hid, "hid");
    }

    async function connectHid() {
        if (!navigator.hid) {
            throw new Error("WebHID is not available in this browser.");
        }
        var devices = await navigator.hid.requestDevice({
            filters: [{ usagePage: 0x0008 }]
        });
        if (!devices || !devices.length) return null;
        var device = devices[0];
        if (!device.opened) await device.open();
        device.addEventListener("inputreport", onHidReport);
        hid.device = device;
        report("HID scanner ready: " + (device.productName || "device"), "ok");
        return device;
    }

    function pickUsbEndpoint(device) {
        var configuration = device.configuration;
        if (!configuration) return null;
        var interfaces = configuration.interfaces || [];
        for (var index = 0; index < interfaces.length; index += 1) {
            var alternate = interfaces[index].alternate || {};
            var endpoints = alternate.endpoints || [];
            for (var endpointIndex = 0; endpointIndex < endpoints.length; endpointIndex += 1) {
                var endpoint = endpoints[endpointIndex];
                if (endpoint.direction === "in" && (endpoint.type === "bulk" || endpoint.type === "interrupt")) {
                    return {
                        interfaceNumber: interfaces[index].interfaceNumber,
                        endpointNumber: endpoint.endpointNumber
                    };
                }
            }
        }
        return null;
    }

    async function readUsb() {
        if (!usb.device || usb.reading) return;
        usb.reading = true;
        try {
            while (usb.device && usb.reading) {
                var result = await usb.device.transferIn(usb.endpoint, 64);
                if (!result || result.status !== "ok") break;
                consumeBytes(hidBytes(result.data), usb, "usb");
            }
        } catch (error) {
            if (usb.device) report("USB scanner disconnected.", "warn");
        } finally {
            usb.reading = false;
        }
    }

    async function connectUsb() {
        if (!navigator.usb) {
            throw new Error("WebUSB is not available in this browser.");
        }
        var device = await navigator.usb.requestDevice({ filters: [] });
        if (!device) return null;
        await device.open();
        if (!device.configuration) await device.selectConfiguration(1);
        var target = pickUsbEndpoint(device);
        if (!target) {
            await device.close();
            throw new Error("That USB device has no readable endpoint.");
        }
        await device.claimInterface(target.interfaceNumber);
        usb.device = device;
        usb.endpoint = target.endpointNumber;
        report("USB scanner ready: " + (device.productName || "device"), "ok");
        readUsb();
        return device;
    }

    async function disconnect() {
        if (hid.device) {
            try {
                hid.device.removeEventListener("inputreport", onHidReport);
                if (hid.device.opened) await hid.device.close();
            } catch (error) {
                /* Device may have been unplugged. */
            }
            hid.device = null;
        }
        if (usb.device) {
            usb.reading = false;
            try {
                await usb.device.close();
            } catch (error) {
                /* Device may have been unplugged. */
            }
            usb.device = null;
            usb.endpoint = null;
        }
        report("Keyboard wedge active. Hardware scanner released.", "idle");
    }

    document.addEventListener("keydown", onKeyDown, true);

    window.POSScanner = {
        init: function (options) {
            if (options) {
                Object.keys(options).forEach(function (key) {
                    config[key] = options[key];
                });
            }
            return window.POSScanner;
        },
        connectHid: connectHid,
        connectUsb: connectUsb,
        disconnect: disconnect,
        supportsHid: !!navigator.hid,
        supportsUsb: !!navigator.usb
    };
})(window, document);
