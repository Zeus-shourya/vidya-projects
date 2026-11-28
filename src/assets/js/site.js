/* Vidya Projects - site behaviour (no dependencies) */
(function () {
  "use strict";
  var doc = document, body = doc.body;
  var $ = function (s, r) { return (r || doc).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || doc).querySelectorAll(s)); };

  function track(name, params) {
    if (typeof window.gtag === "function") window.gtag("event", name, params || {});
  }

  /* header shadow on scroll */
  var hdr = $(".hdr");
  function onScroll() { if (hdr) hdr.classList.toggle("is-scrolled", window.scrollY > 8); }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* mobile menu */
  var burger = $(".burger"), nav = $("#nav");
  function setNav(open) {
    body.classList.toggle("nav-open", open);
    if (burger) {
      burger.setAttribute("aria-expanded", open ? "true" : "false");
      burger.setAttribute("aria-label", open ? "Close menu" : "Open menu");
      var use = $("use", burger);
      if (use) use.setAttribute("href", open ? "#i-close" : "#i-menu");
    }
  }
  if (burger) burger.addEventListener("click", function () { setNav(!body.classList.contains("nav-open")); });
  if (nav) nav.addEventListener("click", function (e) { if (e.target.closest("a")) setNav(false); });

  /* services dropdown */
  $$(".dd").forEach(function (dd) {
    var btn = $(".dd-btn", dd);
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      var open = !dd.classList.contains("is-open");
      dd.classList.toggle("is-open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  });
  doc.addEventListener("click", function (e) {
    $$(".dd.is-open").forEach(function (dd) {
      if (!dd.contains(e.target)) { dd.classList.remove("is-open"); $(".dd-btn", dd).setAttribute("aria-expanded", "false"); }
    });
  });
  doc.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    setNav(false);
    $$(".dd.is-open").forEach(function (dd) { dd.classList.remove("is-open"); $(".dd-btn", dd).setAttribute("aria-expanded", "false"); });
    closeLightbox();
  });

  /* reveal on scroll */
  var rv = $$(".rv");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    rv.forEach(function (el) { io.observe(el); });
  } else {
    rv.forEach(function (el) { el.classList.add("in"); });
  }

  /* analytics on contact clicks */
  doc.addEventListener("click", function (e) {
    var a = e.target.closest("[data-track]");
    if (!a) return;
    var how = a.getAttribute("data-track");
    track(how === "call" ? "click_call" : "click_whatsapp", { link_url: a.href, page_path: location.pathname });
  });

  /* project filters */
  var grid = $("[data-filterable]");
  if (grid) {
    var state = { cat: "all", status: "all" };
    var noMatch = $(".no-match");
    $$(".chip[data-cat], .chip[data-status]").forEach(function (chip) {
      chip.addEventListener("click", function () {
        var group = chip.hasAttribute("data-cat") ? "cat" : "status";
        state[group] = chip.getAttribute("data-" + group);
        $$(".chip[data-" + group + "]").forEach(function (c) { c.setAttribute("aria-pressed", c === chip ? "true" : "false"); });
        var shown = 0;
        $$(".pcard", grid).forEach(function (card) {
          var ok = (state.cat === "all" || card.getAttribute("data-cat") === state.cat) &&
                   (state.status === "all" || card.getAttribute("data-status") === state.status);
          card.classList.toggle("is-hidden", !ok);
          if (ok) { shown++; card.classList.add("in"); }
        });
        if (noMatch) noMatch.classList.toggle("is-shown", shown === 0);
      });
    });
  }

  /* WhatsApp enquiry forms */
  $$("form[data-wa-form]").forEach(function (form) {
    var status = $(".lf-status", form);
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var ok = true;
      $$("[required]", form).forEach(function (f) {
        var bad = !f.value.trim() || (f.type === "tel" && f.value.replace(/\D/g, "").length < 10);
        f.closest(".fld").classList.toggle("is-invalid", bad);
        if (bad && ok) { f.focus(); ok = false; }
      });
      if (!ok) {
        status.textContent = "Please fill your name, a 10-digit mobile number and what you want to build.";
        status.classList.add("is-error");
        return;
      }
      var d = {};
      $$("input, select, textarea", form).forEach(function (f) { d[f.name] = f.value.trim(); });
      var lines = ["Hi Vidya Projects! I'd like a quote for my construction project.", "",
        "Name: " + d.name, "Mobile: " + d.phone, "Project: " + d.type];
      if (d.location) lines.push("Location: " + d.location);
      if (d.size) lines.push("Plot size: " + d.size);
      if (d.msg) lines.push("Details: " + d.msg);
      lines.push("", "(Sent from " + location.href.split("#")[0] + ")");
      var text = lines.join("\n");
      var endpoint = form.getAttribute("data-endpoint");
      if (endpoint) {
        try {
          var fd = new FormData();
          Object.keys(d).forEach(function (k) { fd.append(k, d[k]); });
          fd.append("page", location.href);
          fetch(endpoint, { method: "POST", body: fd, mode: "no-cors" }).catch(function () {});
        } catch (err) { /* ignore */ }
      }
      track("generate_lead", { method: "whatsapp_form", project_type: d.type });
      status.classList.remove("is-error");
      status.textContent = "Opening WhatsApp... If it doesn't open, call us and we'll take your details.";
      window.open("https://wa.me/" + form.getAttribute("data-wa") + "?text=" + encodeURIComponent(text), "_blank", "noopener");
    });
    $$("input, select", form).forEach(function (f) {
      f.addEventListener("input", function () { var fl = f.closest(".fld"); if (fl) fl.classList.remove("is-invalid"); });
    });
  });

  /* lightbox for project galleries */
  var lb;
  function closeLightbox() { if (lb) { lb.remove(); lb = null; } }
  doc.addEventListener("click", function (e) {
    var a = e.target.closest("a[data-lightbox]");
    if (!a) return;
    e.preventDefault();
    closeLightbox();
    lb = doc.createElement("div");
    lb.className = "lightbox";
    lb.setAttribute("role", "dialog");
    lb.setAttribute("aria-label", "Photo");
    var img = a.querySelector("img");
    lb.innerHTML = '<img alt=""><button type="button" aria-label="Close photo"><svg class="ic" aria-hidden="true"><use href="#i-close"/></svg></button>';
    lb.firstChild.src = a.href;
    lb.firstChild.alt = img ? img.alt : "";
    lb.addEventListener("click", function (ev) { if (ev.target === lb || ev.target.closest("button")) closeLightbox(); });
    body.appendChild(lb);
    lb.querySelector("button").focus();
  });

  /* construction cost estimator */
  var cfgEl = $("#cost-config"), est = $("[data-estimator]");
  if (cfgEl && est) {
    var cfg = JSON.parse(cfgEl.textContent);
    var area = $("#est-area", est), areaOut = $("#est-area-out", est);
    var unit = "sqft";
    var SQYD = 9;
    var SPLIT = [["Foundation", 15, "#FFC629"], ["Structure", 30, "#4C8DFF"], ["Masonry & plaster", 20, "#9CC3FF"], ["Services (MEP)", 15, "#5BE584"], ["Finishing", 20, "#FF8A65"]];
    var MONTHS = { 1: "5-7", 2: "7-10", 3: "9-12", 4: "11-14", 5: "13-16" };

    function inr(n) {
      if (n >= 1e7) return "₹" + parseFloat((n / 1e7).toFixed(2)) + " Cr";
      return "₹" + parseFloat((n / 1e5).toFixed(1)) + " lakh";
    }
    function num(n) { return Math.round(n).toLocaleString("en-IN"); }
    function val(name) { var c = $("input[name='" + name + "']:checked", est); return c ? c.value : null; }

    function calc() {
      var perFloor = +area.value;                 // always sq ft internally
      var floors = +val("floors");
      var pkg = val("pkg");
      var r = cfg[pkg];
      var stilt = $("#est-stilt", est).checked;
      var base = $("#est-base", est).checked;
      var sqftFloors = perFloor * floors;
      var lo = sqftFloors * r[0], hi = sqftFloors * r[1];
      var lines = [["Covered area", num(sqftFloors) + " sq ft (" + floors + (floors > 1 ? " floors" : " floor") + ")"],
                   ["Rate (" + pkg + ")", "₹" + num(r[0]) + "–" + num(r[1]) + " / sq ft"]];
      if (stilt) {
        var s = perFloor * (1 - cfg.stiltFactor);
        lo -= s * r[0]; hi -= s * r[1];
        lines.push(["Stilt parking", "ground floor at " + Math.round(cfg.stiltFactor * 100) + "% rate"]);
      }
      if (base) {
        var f = 1 + cfg.basementExtraPct / 100;
        lo += perFloor * r[0] * f; hi += perFloor * r[1] * f;
        lines.push(["Basement", num(perFloor) + " sq ft at +" + cfg.basementExtraPct + "%"]);
      }
      lines.push(["Typical timeline", MONTHS[floors] + " months"]);
      $("#est-total", est).textContent = inr(lo) + " – " + inr(hi);
      $("#est-sub", est).textContent = "About " + inr((lo + hi) / 2) + " at the middle of the range";
      $("#est-lines", est).innerHTML = lines.map(function (l) { return "<div><dt>" + l[0] + "</dt><dd>" + l[1] + "</dd></div>"; }).join("");
      var mid = (lo + hi) / 2;
      $("#split-bar", est).innerHTML = SPLIT.map(function (s) { return '<span style="width:' + s[1] + "%;background:" + s[2] + '"></span>'; }).join("");
      $("#split-legend", est).innerHTML = SPLIT.map(function (s) { return '<span><i style="background:' + s[2] + '"></i>' + s[0] + " " + inr(mid * s[1] / 100) + "</span>"; }).join("");
      var msg = ["Hi Vidya Projects! I used the cost estimator on your website.", "",
        "Covered area per floor: " + num(perFloor) + " sq ft (" + num(perFloor / SQYD) + " sq yd)",
        "Floors: " + floors + (stilt ? " (ground as stilt parking)" : "") + (base ? " + basement" : ""),
        "Package: " + pkg, "Estimate: " + inr(lo) + " - " + inr(hi), "",
        "Please share an exact quote for my plot."].join("\n");
      $("#est-wa", est).href = "https://wa.me/" + cfg.wa + "?text=" + encodeURIComponent(msg);
    }
    function showArea() {
      var v = +area.value;
      areaOut.textContent = unit === "sqft" ? num(v) + " sq ft" : num(v / SQYD) + " sq yd";
    }
    area.addEventListener("input", function () { showArea(); calc(); });
    $$("input", est).forEach(function (i) { if (i !== area) i.addEventListener("change", calc); });
    $$(".unit-toggle button", est).forEach(function (b) {
      b.addEventListener("click", function () {
        unit = b.getAttribute("data-unit");
        $$(".unit-toggle button", est).forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        showArea();
      });
    });
    $("#est-wa", est).addEventListener("click", function () { track("generate_lead", { method: "estimator_whatsapp" }); });
    showArea();
    calc();
  }
})();
