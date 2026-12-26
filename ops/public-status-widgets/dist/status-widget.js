(() => {
  const dataNode = document.getElementById("public-status-data");
  if (!dataNode) {
    return;
  }

  let payload;
  try {
    payload = JSON.parse(dataNode.textContent || "{}");
  } catch {
    return;
  }

  const formatRelative = (iso) => {
    if (!iso || iso === "Not reported") {
      return iso || "Not reported";
    }
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) {
      return iso;
    }
    const seconds = Math.round((Date.now() - date.getTime()) / 1000);
    const abs = Math.abs(seconds);
    const unit = abs < 90 ? "second" : abs < 5400 ? "minute" : abs < 129600 ? "hour" : "day";
    const divisor = unit === "second" ? 1 : unit === "minute" ? 60 : unit === "hour" ? 3600 : 86400;
    const value = Math.round(seconds / divisor);
    return new Intl.RelativeTimeFormat(undefined, { numeric: "auto" }).format(-value, unit);
  };

  document.querySelectorAll(".psw-time[data-timestamp]").forEach((node) => {
    const original = node.getAttribute("data-timestamp");
    node.setAttribute("title", original || "");
    node.textContent = formatRelative(original);
  });

  if (payload.active_incident_count > 0) {
    document.documentElement.dataset.publicStatusActive = "true";
  }
})();
