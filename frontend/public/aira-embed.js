(() => {
  const source = new URL(document.currentScript.src);
  const frame = document.createElement("iframe");
  frame.src = new URL("/embed", source).href;
  frame.title = "AIRA Adventure Assistant";
  frame.allow = "microphone";
  const style = frame.style;
  Object.assign(style, {
    position: "fixed", bottom: "0", right: "0", border: "0",
    background: "transparent", zIndex: "2147483647",
  });
  function resize(open) {
    style.width = open ? "min(400px, 100vw)" : "104px";
    style.height = open ? "min(650px, 100dvh)" : "104px";
  }
  resize(false);
  window.addEventListener("message", event => {
    if (event.origin === source.origin && event.source === frame.contentWindow && event.data?.type === "aira:resize") {
      resize(event.data.open === true);
    }
  });
  if (document.body) document.body.append(frame);
  else document.addEventListener("DOMContentLoaded", () => document.body.append(frame), { once: true });
})();
