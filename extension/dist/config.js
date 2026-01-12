"use strict";
/**
 * Centralized configuration for the thiCodingAssistant extension.
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.LOCAL_BACKEND = exports.SERVER_BACKEND = void 0;
/**
 * Server backend URL (Kubernetes deployment on THI network).
 * Requires VPN connection to THI network.
 */
exports.SERVER_BACKEND = 'http://10.10.240.8:30015';
/**
 * Local backend URL for development or offline use.
 * Start with: py app.py in backend/ directory.
 */
exports.LOCAL_BACKEND = 'http://127.0.0.1:3000';
//# sourceMappingURL=config.js.map