// Login with the admin token (only when ADMIN_TOKEN is set).

import { api } from "../core/api.js";
import { $ } from "../core/dom.js";

$("#login").addEventListener("submit", async (event) => {
  event.preventDefault();
  await api.post("auth/login", { token: $("#token").value });
  location.href = "/";
});
