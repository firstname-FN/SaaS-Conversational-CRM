import { useEffect, useRef, useState } from "react";
import { Download, RefreshCw, WifiOff } from "lucide-react";

type InstallEvent = Event & { prompt(): Promise<{ outcome: "accepted" | "dismissed" }> };

export function useWorkspaceApp() {
  const [offer, setOffer] = useState<InstallEvent | null>(null);
  const [standalone, setStandalone] = useState(
    () =>
      matchMedia("(display-mode: standalone)").matches ||
      (navigator as Navigator & { standalone?: boolean }).standalone === true,
  );
  const [waiting, setWaiting] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!isSecureContext || window.top !== window || !("serviceWorker" in navigator)) {
      setUnavailable(true);
      return;
    }
    const listeners = new AbortController();
    const { signal } = listeners;
    window.addEventListener(
      "beforeinstallprompt",
      (event) => {
        event.preventDefault();
        setOffer(event as InstallEvent);
        setMessage("");
      },
      { signal },
    );
    window.addEventListener(
      "appinstalled",
      () => {
        setOffer(null);
        setStandalone(true);
        setMessage("OmniFlow installed.");
      },
      { signal },
    );
    navigator.serviceWorker
      .register("/sw.js", { scope: "/", updateViaCache: "none" })
      .then((reg) => {
        if (signal.aborted) return;
        function observe() {
          setWaiting(Boolean(reg.waiting));
          const worker = reg.installing;
          worker?.addEventListener(
            "statechange",
            () => {
              if (worker.state === "installed" && reg.active) setWaiting(true);
              if (worker.state === "redundant" && !reg.active) setUnavailable(true);
            },
            { signal },
          );
        }
        observe();
        reg.addEventListener("updatefound", observe, { signal });
      })
      .catch(() => {
        if (!signal.aborted) setUnavailable(true);
      });
    return () => listeners.abort();
  }, []);

  async function install() {
    if (!offer) return;
    setOffer(null);
    try {
      const choice = await offer.prompt();
      if (choice.outcome === "dismissed") setMessage("Installation dismissed.");
    } catch {
      setMessage("Installation unavailable. Check your browser’s app menu.");
    }
  }
  const button =
    offer && !standalone && !unavailable ? (
      <button aria-label="Install OmniFlow" title="Install OmniFlow" onClick={install}>
        <Download />
        <span>Install OmniFlow</span>
      </button>
    ) : null;
  const guide = (
    <section className="install-guide">
      <h3>OmniFlow CRM</h3>
      <p>
        {standalone
          ? "OmniFlow is installed."
          : unavailable
            ? "The offline shell is unavailable here. Open the workspace directly in a supported secure browser."
            : "Use Install OmniFlow when offered, or your browser’s Install app option. On iPhone or iPad, open Safari, tap Share, then Add to Home Screen."}
      </p>
      <p>Private records require a connection. Changes are never queued offline.</p>
      {button}
    </section>
  );
  const notice = waiting
    ? "Update ready. Finish your work, close all OmniFlow tabs and app windows, then reopen."
    : message;
  return { button, guide, notice };
}

export function OfflineLock({ retry }: { retry: () => Promise<void> }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus();
  }, []);
  const [checking, setChecking] = useState(false);
  const [failed, setFailed] = useState(false);
  async function check() {
    if (checking) return;
    setChecking(true);
    await retry();
    setFailed(true);
    setChecking(false);
  }
  return (
    <main className="offline-lock">
      <section>
        <img src="/icon-192.png" width="56" height="56" alt="OmniFlow" />
        <h1 tabIndex={-1} ref={heading}>
          Offline · Private workspace locked
        </h1>
        <p>Offline. Reconnect to verify access.</p>
        <p>No changes are queued. Check the latest records before retrying an interrupted action.</p>
        <button className="primary" aria-disabled={checking} onClick={check}>
          <RefreshCw />
          {checking ? "Checking…" : "Check connection"}
        </button>
        <div role="status">
          {checking ? "Checking connection…" : failed && (
            <>
              <WifiOff /> Unable to connect. Check your network.
            </>
          )}
        </div>
      </section>
    </main>
  );
}
