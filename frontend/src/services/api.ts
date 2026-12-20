import axios from "axios";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 60000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("outcomeiq_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const path = window.location.pathname;
      if (path !== "/login" && path !== "/forgot-password" && path !== "/reset-password") {
        localStorage.removeItem("outcomeiq_token");
        localStorage.removeItem("outcomeiq_user");
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err: any, fallback = "Something went wrong."): string {
  if (err?.response?.data?.detail) {
    if (typeof err.response.data.detail === "string") return err.response.data.detail;
    return JSON.stringify(err.response.data.detail);
  }
  if (err?.message) return err.message;
  return fallback;
}
