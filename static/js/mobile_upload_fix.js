document.addEventListener("DOMContentLoaded", function () {
  var supportsFileReplace = false;
  try {
    var t = document.createElement("input"); t.type = "file";
    var d = new DataTransfer(); d.items.add(new File(["x"], "x.txt"));
    t.files = d.files; supportsFileReplace = t.files && t.files.length === 1;
  } catch (e) {}
  var activeJobs = 0;
  function lockSubmit(locked) {
    document.querySelectorAll('form button[type="submit"], form input[type="submit"]').forEach(function (b) { b.disabled = locked; });
  }
  function resizeFast(file, is360) {
    return new Promise(function (resolve) {
      if (!file || !file.type || !file.type.startsWith("image/")) return resolve(file);
      if (file.size < 500 * 1024 && /image\/(jpeg|png|webp)/.test(file.type)) return resolve(file);
      var maxDim = is360 ? 2800 : 1400, quality = is360 ? 0.82 : 0.78, done = false;
      var timer = setTimeout(function () { if (!done) { done = true; resolve(file); } }, 6000);
      function finish(r) { if (!done) { done = true; clearTimeout(timer); resolve(r); } }
      if (typeof createImageBitmap === "function") {
        createImageBitmap(file, { resizeWidth: maxDim, resizeQuality: "medium" }).then(function (bmp) {
          var c = document.createElement("canvas"); c.width = bmp.width; c.height = bmp.height;
          c.getContext("2d").drawImage(bmp, 0, 0); if (bmp.close) bmp.close();
          c.toBlob(function (blob) {
            if (!blob) return finish(file);
            var base = (file.name || "camera").replace(/\.[^/.]+$/, "");
            var out = new File([blob], base + ".jpg", { type: "image/jpeg", lastModified: Date.now() });
            finish(out.size < file.size || file.type === "image/heic" ? out : file);
          }, "image/jpeg", quality);
        }).catch(function () { finish(file); });
      } else finish(file);
    });
  }
  document.querySelectorAll('input[type="file"]:not(#chatCam):not(#chatGal):not([data-no-global])').forEach(function (input) {
    input.addEventListener("change", async function () {
      var files = Array.from(input.files || []);
      if (!files.length) return;
      var badge = input.parentElement.querySelector(".vju-upload-status");
      if (!badge) { badge = document.createElement("div"); badge.className = "vju-upload-status small mt-1 fw-medium"; input.insertAdjacentElement("afterend", badge); }
      var totalMB = (files.reduce(function (s, f) { return s + f.size; }, 0) / (1024 * 1024)).toFixed(1);
      badge.className = "vju-upload-status small mt-1 fw-medium text-primary";
      badge.textContent = "Đang xử lý " + files.length + " ảnh (" + totalMB + " MB)...";
      if (!supportsFileReplace) {
        badge.className = "vju-upload-status small mt-1 fw-medium text-success";
        badge.textContent = "Đã chọn " + files.length + " ảnh (" + totalMB + " MB) - sẵn sàng tải lên";
        return;
      }
      activeJobs++; lockSubmit(true);
      try {
        var hint = ((input.name || "") + " " + (input.id || "")).toLowerCase();
        var is360 = hint.indexOf("360") !== -1 || hint.indexOf("pano") !== -1;
        var outFiles = await Promise.all(files.map(function (f) { return resizeFast(f, is360); }));
        var dt = new DataTransfer(); outFiles.forEach(function (f) { dt.items.add(f); }); input.files = dt.files;
        var finalKB = Math.round(outFiles.reduce(function (s, f) { return s + f.size; }, 0) / 1024);
        badge.className = "vju-upload-status small mt-1 fw-medium text-success";
        badge.textContent = "Đã nén gọn " + outFiles.length + " ảnh (" + finalKB + " KB) - sẵn sàng đăng tin";
      } catch (e) {
        badge.className = "vju-upload-status small mt-1 fw-medium text-success";
        badge.textContent = "Đã chọn " + files.length + " ảnh - sẵn sàng tải lên";
      } finally { activeJobs = Math.max(0, activeJobs - 1); if (activeJobs === 0) lockSubmit(false); }
    });
  });
});
