"use strict";

async function showConnection() {
    const status = document.getElementById("connect-status");
    try {
        const response = await fetch("/connect/config", { cache: "no-store" });
        if (!response.ok) throw new Error("Could not load the Wi-Fi address.");
        const { url } = await response.json();
        if (!url) {
            status.textContent = "Wi-Fi sharing is off. Run bash start-lan.sh on the laptop to turn it on.";
            return;
        }
        status.textContent = "Join the same Wi-Fi as this laptop, then scan with your phone’s camera.";
        const link = document.getElementById("connect-url");
        link.href = url;
        link.textContent = url;
        link.hidden = false;
        const qr = document.getElementById("connect-qr");
        qr.addEventListener("load", () => { qr.hidden = false; }, { once: true });
        qr.src = "/connect/qr.png";
    } catch {
        status.textContent = "Could not load the Wi-Fi address. Reload this page to retry.";
    }
}

showConnection();
