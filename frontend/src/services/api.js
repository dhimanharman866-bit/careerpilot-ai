import axios from "axios";

const api = axios.create({
    baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
});

// Remove credentials left by older builds.
localStorage.removeItem("token");
let token;

export function signIn(value) {
    token = value;
}

export function signOut() {
    token = undefined;
    window.location.replace("/login");
}

api.interceptors.request.use((config) => {
    if (token && !["/register", "/login"].includes(config.url)) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

api.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401 && error.config?.url !== "/login") signOut();
        return Promise.reject(error);
    }
);

export default api;
