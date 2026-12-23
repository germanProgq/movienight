// Запросы к серверу. Все остальные файлы обращаются к API только через этот.

const API = "/api/v1";

// sessionStorage у каждой вкладки свой: в двух вкладках можно войти под разными людьми
export const session = {
  get token() {
    return sessionStorage.getItem("token");
  },
  get name() {
    return sessionStorage.getItem("name");
  },
  start({ access_token, user }) {
    sessionStorage.setItem("token", access_token);
    sessionStorage.setItem("name", user.display_name);
  },
  end() {
    sessionStorage.clear();
  },
};

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function request(method, path, body) {
  const headers = {};
  if (session.token) headers.Authorization = `Bearer ${session.token}`;
  if (body) headers["Content-Type"] = "application/json";

  let response;
  try {
    response = await fetch(API + path, { method, headers, body: body && JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "Нет связи с сервером. Проверьте подключение и повторите.");
  }

  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (response.ok) return data;

  // Токен истёк: возвращаемся на страницу входа
  if (response.status === 401 && session.token) {
    session.end();
    window.dispatchEvent(new Event("session-ended"));
  }
  throw new ApiError(response.status, data?.error?.message ?? "Сервер ответил ошибкой. Попробуйте позже.");
}

export const api = {
  get: (path) => request("GET", path),
  post: (path, body) => request("POST", path, body),
  put: (path, body) => request("PUT", path, body),
  patch: (path, body) => request("PATCH", path, body),
  delete: (path) => request("DELETE", path),
};
