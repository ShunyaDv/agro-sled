export async function api(path, body, signal) {
  const options = { signal, credentials: "same-origin", headers: { Accept: "application/json" } };
  if (body !== undefined) {
    const csrf = document.cookie.split("; ").find((cookie) => cookie.startsWith("csrftoken="));
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    if (csrf) options.headers["X-CSRFToken"] = decodeURIComponent(csrf.slice(10));
    options.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch("/api/" + path, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Сервер недоступен. Проверьте подключение и повторите попытку.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const fieldError = data && Object.values(data).flat().find((value) => typeof value === "string");
    throw new Error(data?.detail || fieldError || "Запрос не выполнен. Обновите страницу и попробуйте ещё раз.");
  }
  return data;
}

export function codeFromInput(value) {
  const candidate = value.trim();
  try {
    return new URL(candidate).pathname.match(/^\/scan\/([^/]+)\/?$/)?.[1] || candidate;
  } catch {
    return candidate;
  }
}

export function clock(seconds = 0) {
  const minutes = Math.floor(seconds / 60);
  return [minutes, seconds % 60].map((value) => String(value).padStart(2, "0")).join(":");
}
