
import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  timeout: 30000,
  withCredentials: true,
});

// Prevent multiple session-expiry events from concurrent requests.
let sessionExpiryEventDispatched = false;

// Read a browser cookie by name.
function getCookie(name: string): string | null {
  const cookie = document.cookie
    .split("; ")
    .find((item) => item.startsWith(`${name}=`));

  if (!cookie) {
    return null;
  }

  return decodeURIComponent(cookie.substring(name.length + 1));
}

// Identify authentication endpoints that should not trigger session expiry.
function isPublicAuthEndpoint(url?: string): boolean {
  if (!url) {
    return false;
  }

  const pathname = url.split("?")[0].replace(/\/+$/, "");

  const publicEndpoints = [
    "/auth/login",
    "/auth/register",
    "/auth/verify-email",
    "/auth/resend-verification",
    "/auth/forgot-password",
    "/auth/reset-password",
  ];

  return publicEndpoints.some((endpoint) => pathname.endsWith(endpoint));
}

// Automatically attach the CSRF token to unsafe requests.
// Let the browser/Axios set the correct Content-Type for FormData.
api.interceptors.request.use((config) => {
  const method = config.method?.toLowerCase();
  const safeMethods = ["get", "head", "options"];

  if (!method || safeMethods.includes(method)) {
    return config;
  }

  const csrfToken = getCookie("csrf_token");

  if (csrfToken) {
    config.headers.set("X-CSRF-Token", csrfToken);
  }

  // FormData must use a browser-generated multipart boundary.
  if (
    typeof FormData !== "undefined" &&
    config.data instanceof FormData
  ) {
    config.headers.delete("Content-Type");
  }

  return config;
});

// Handle successful responses.
api.interceptors.response.use(
  (response) => {
    const url = response.config.url ?? "";

    // A successful login starts a new authenticated session.
    if (url.split("?")[0].replace(/\/+$/, "").endsWith("/auth/login")) {
      sessionExpiryEventDispatched = false;
    }

    return response;
  },

  (error) => {
    const status = error.response?.status;
    const url = error.config?.url;

    // Only authenticated requests returning 401 can expire a session.
    if (
      status === 401 &&
      !isPublicAuthEndpoint(url) &&
      !sessionExpiryEventDispatched
    ) {
      sessionExpiryEventDispatched = true;

      window.dispatchEvent(
        new CustomEvent("northstar:session-expired")
      );
    }

    return Promise.reject(error);
  }
);

export default api;
