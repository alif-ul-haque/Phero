/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** local: Round-1 store in this browser (default). api: the FastAPI backend at VITE_API_URL. */
  readonly VITE_DATA_MODE?: string;
  /** Backend base URL for api mode, e.g. http://localhost:8000 */
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
