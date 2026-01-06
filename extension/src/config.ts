/**
 * Centralized configuration for the thiCodingAssistant extension.
 */

/**
 * Get the backend port from environment variable or use default.
 */
const PORT = process.env.PORT || process.env.BACKEND_PORT || '3000';
const SERVER_BACKEND_PORT = process.env.SERVER_BACKEND_PORT || '30016';

/**
 * Server backend URL (Kubernetes deployment on THI network).
 * Requires VPN connection to THI network.
 */
export const SERVER_BACKEND = process.env.SERVER_BACKEND || `http://10.10.240.8:${SERVER_BACKEND_PORT}`;

/**
 * Local backend URL for development or offline use.
 * Start with: py app.py in backend/ directory.
 */
export const LOCAL_BACKEND = process.env.LOCAL_BACKEND || `http://127.0.0.1:${PORT}`;

