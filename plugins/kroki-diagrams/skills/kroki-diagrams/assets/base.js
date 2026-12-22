const kd = {
  data: JSON.parse(document.getElementById("kd-data").textContent),
  read(key, allowed) {
    try {
      const value = localStorage.getItem(key);
      return allowed.includes(value) ? value : allowed[0];
    } catch {
      return allowed[0];
    }
  },
  write(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch {
      return;
    }
  },
  el(tag, props, children) {
    const node = Object.assign(document.createElement(tag), props || {});
    node.append(...(children || []));
    return node;
  },
  theme(name, keep) {
    document.documentElement.dataset.theme = name;
    document.getElementById("kd-theme").textContent = name === "dark" ? "☀ Light" : "☾ Dark";
    if (keep) {
      kd.write("kd-theme", name);
    }
  },
  toast(message) {
    const box = document.getElementById("kd-toast");
    box.textContent = message;
    box.classList.add("show");
    clearTimeout(kd.timer);
    kd.timer = setTimeout(() => box.classList.remove("show"), 1600);
  },
  fallbackCopy(text) {
    const focused = document.activeElement;
    const area = kd.el("textarea", { value: text });
    document.body.append(area);
    area.select();
    const done = document.execCommand("copy");
    area.remove();
    focused.focus();
    return done;
  },
  copy(text) {
    const done = () => kd.toast("Kroki link copied");
    const failed = () => kd.toast(kd.fallbackCopy(text) ? "Kroki link copied" : "Copy failed: " + text);
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, failed);
    } else {
      failed();
    }
  },
};
kd.system = matchMedia("(prefers-color-scheme: dark)").matches ? ["dark", "light"] : ["light", "dark"];
kd.theme(kd.read("kd-theme", kd.system));
document.getElementById("kd-theme").addEventListener("click", () => {
  kd.theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true);
});
