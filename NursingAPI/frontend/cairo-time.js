"use strict";

window.HayahTime = (() => {
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Africa/Cairo", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23"
  });

  function input(value) {
    if (!value) return "";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "";
    const p = Object.fromEntries(formatter.formatToParts(date).map((part) => [part.type, part.value]));
    return p.year + "-" + p.month + "-" + p.day + "T" + p.hour + ":" + p.minute;
  }

  function fromInput(value) {
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value || "")) return null;
    const [year, month, day, hour, minute] = value.match(/\d+/g).map(Number);
    const target = Date.UTC(year, month - 1, day, hour, minute);
    let guess = target;
    for (let i = 0; i < 4; i++) {
      const local = input(guess);
      if (!local) return null;
      const parts = local.match(/\d+/g).map(Number);
      const represented = Date.UTC(parts[0], parts[1] - 1, parts[2], parts[3], parts[4]);
      guess += target - represented;
    }
    if (input(guess) !== value) return null;
    const earlier = guess - 3600000;
    return new Date(input(earlier) === value ? earlier : guess).toISOString();
  }

  return { input, fromInput };
})();
