/**
 * Centralized configuration for the thiCodingAssistant extension.
 */

/**
 * Server backend URL (Kubernetes deployment on THI network).
 * Requires VPN connection to THI network.
 */
export const SERVER_BACKEND = 'http://10.10.240.8:30016';

/**
 * Local backend URL for development or offline use.
 * Start with: py app.py in backend/ directory.
 */
export const LOCAL_BACKEND = 'http://127.0.0.1:3000';
