// Lets people pick several photos at once, and still sends them one by one,
// because the server has little memory. Without JavaScript the form sends a single photo.
const form = document.querySelector("[data-upload-one-by-one]");

if (form) {
  const input = form.elements.image;
  const status = form.querySelector("[data-upload-status]");
  input.multiple = true;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    const files = [...input.files];
    for (const [index, file] of files.entries()) {
      status.textContent = `Uploading photo ${index + 1} of ${files.length}`;
      const problem = await upload(file);
      if (problem) {
        status.textContent = `${file.name}: ${problem} Reload the page to see the photos that were added.`;
        button.disabled = false;
        return;
      }
    }
    location.reload();
  });
}

async function upload(file) {
  const data = new FormData();
  data.set("csrf_token", form.elements.csrf_token.value);
  data.set("image", file);
  try {
    const response = await fetch(form.action, { method: "POST", body: data });
    if (response.ok) return "";
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    return page.querySelector("#image-problem")?.textContent ?? "This photo was not accepted.";
  } catch {
    return "The connection failed.";
  }
}
