// JSON API client. Errors become ApiError with the server's error code.

import { toast } from "./ui.js";

export class ApiError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

function url(path, params) {
  const u = new URL(path.startsWith("/") ? path : `/api/v1/${path}`, window.location.origin);
  for (const [key, value] of Object.entries(params || {})) {
    if (value !== null && value !== undefined && value !== "") u.searchParams.set(key, value);
  }
  return u;
}

async function request(method, path, { params, body, quiet } = {}) {
  const init = { method, headers: { Accept: "application/json" }, credentials: "same-origin" };
  if (body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const response = await fetch(url(path, params), init);
  if (response.status === 401) { window.location.href = "/login"; throw new ApiError(401, "login", "login"); }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const err = data?.error || { code: "http_" + response.status, message: data?.detail ? JSON.stringify(data.detail) : response.statusText };
    if (!quiet) toast(err.message, "bad");
    throw new ApiError(response.status, err.code, err.message);
  }
  return data;
}

export const api = {
  get: (path, params, opts) => request("GET", path, { params, ...opts }),
  post: (path, body = {}, opts) => request("POST", path, { body, ...opts }),
  put: (path, body = {}, opts) => request("PUT", path, { body, ...opts }),
  patch: (path, body = {}, opts) => request("PATCH", path, { body, ...opts }),
  del: (path, opts) => request("DELETE", path, opts),
  url,
};
