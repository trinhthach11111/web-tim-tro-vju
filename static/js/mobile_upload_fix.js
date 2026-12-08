document.addEventListener("DOMContentLoaded", function () {
  let activeCompressions = 0;

  function setFormsBusy(busy) {
    document.querySelectorAll('form button[type="submit"], form input[type="submit"]').forEach(function (btn) {
      if (busy) {
        if (!btn.dataset.origText) btn.dataset.origText = btn.innerHTML || btn.value;
        btn.disabled = true;
      } else {
        btn.disabled = false;
        if (btn.dataset.origText) {
          if (btn.tagName === "INPUT") btn.value = btn.dataset.origText;
          else btn.innerHTML = btn.dataset.origText;
        }
      }
    });
  }

  function compressImageFile(file, is360) {
    return new Promise(function (resolve) {
      if (!file || !file.type || !file.type.startsWith("image/")) {
        return resolve(file);
      }
      if (file.size < 450 * 1024 && /image\/(jpeg|png|webp)/.test(file.type)) {
        return resolve(file);
      }

      const maxDim = is360 ? 3200 : 1600;
      const quality = is360 ? 0.85 : 0.80;
      const url = URL.createObjectURL(file);
      const img = new Image();

      img.onload = function () {
        try {
          let w = img.naturalWidth || img.width;
          let h = img.naturalHeight || img.height;
          if (w > maxDim || h > maxDim) {
            if (w >= h) {
              h = Math.round((h * maxDim) / w);
              w = maxDim;
            } else {
              w = Math.round((w * maxDim) / h);
              h = maxDim;
            }
          }
          const canvas = document.createElement("canvas");
          canvas.width = w;
          canvas.height = h;
          const ctx = canvas.getContext("2d");
          ctx.drawImage(img, 0, 0, w, h);
          URL.revokeObjectURL(url);

          canvas.toBlob(
            function (blob) {
              if (!blob) return resolve(file);
              const baseName = file.name.replace(/\.[^/.]+$/, "") || "photo";
              const compressed = new File([blob], baseName + ".jpg", {
                type: "image/jpeg",
                lastModified: Date.now(),
              });
              resolve(compressed.size < file.size || file.type === "image/heic" ? compressed : file);
            },
            "image/jpeg",
            quality
          );
        } catch (e) {
          URL.revokeObjectURL(url);
          resolve(file);
        }
      };

      img.onerror = function () {
        URL.revokeObjectURL(url);
        resolve(file);
      };

      img.src = url;
    });
  }

  document.querySelectorAll('input[type="file"]').forEach(function (input) {
    input.addEventListener(
      "change",
      async function (e) {
        if (input.dataset.vjuProcessed === "1") {
          input.dataset.vjuProcessed = "0";
          return;
        }
        const files = Array.from(input.files || []);
        if (!files.length) return;

        const hasImage = files.some(function (f) {
          return f.type && f.type.startsWith("image/");
        });
        if (!hasImage) return;

        e.stopImmediatePropagation();

        let badge = input.parentElement.querySelector(".vju-upload-status");
        if (!badge) {
          badge = document.createElement("div");
          badge.className = "vju-upload-status small mt-1 fw-medium text-primary";
          input.insertAdjacentElement("afterend", badge);
        }
        badge.textContent = "\u0110ang t\u1ed1i \u01b0u \u1ea3nh t\u1eeb \u0111i\u1ec7n tho\u1ea1i...";

        activeCompressions++;
        setFormsBusy(true);

        try {
          const hint = ((input.name || "") + " " + (input.id || "")).toLowerCase();
          const is360 = hint.includes("360") || hint.includes("pano");
          const processedFiles = await Promise.all(
            files.map(function (f) {
              return compressImageFile(f, is360);
            })
          );

          const dt = new DataTransfer();
          processedFiles.forEach(function (f) {
            dt.items.add(f);
          });
          input.files = dt.files;

          const totalKB = Math.round(
            processedFiles.reduce(function (acc, f) {
              return acc + f.size;
            }, 0) / 1024
          );
          badge.className = "vju-upload-status small mt-1 fw-medium text-success";
          badge.textContent =
            "\u0110\u00e3 t\u1ed1i \u01b0u xong " +
            processedFiles.length +
            " \u1ea3nh (" +
            totalKB +
            " KB - s\u1eb5n s\u00e0ng \u0111\u0103ng t\u1ea3i)";
        } catch (err) {
          badge.textContent = "";
        } finally {
          activeCompressions--;
          if (activeCompressions <= 0) {
            activeCompressions = 0;
            setFormsBusy(false);
          }
          input.dataset.vjuProcessed = "1";
          input.dispatchEvent(new Event("change", { bubbles: true }));
        }
      },
      true
    );
  });

  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function () {
      if (form.querySelector('input[type="file"]')) {
        const btn = form.querySelector('button[type="submit"], input[type="submit"]');
        if (btn && !btn.disabled) {
          setTimeout(function () {
            btn.disabled = true;
            if (btn.tagName === "BUTTON") {
              btn.innerHTML =
                '<span class="spinner-border spinner-border-sm me-1"></span>\u0110ang t\u1ea3i l\u00ean...';
            }
          }, 50);
        }
      }
    });
  });
});
