import { contextBridge, ipcRenderer } from "electron";

// Expose strictly a narrow, typed API surface — never raw ipcRenderer or Node globals.
const clipforgeApi = {
  selectMediaFiles: (): Promise<string[]> =>
    ipcRenderer.invoke("clipforge:select-media-files"),
  revealInExplorer: (filePath: string): Promise<boolean> =>
    ipcRenderer.invoke("clipforge:reveal-in-explorer", filePath),
  getBackendUrl: (): Promise<string> =>
    ipcRenderer.invoke("clipforge:get-backend-url"),
  getAppVersion: (): Promise<string> =>
    ipcRenderer.invoke("clipforge:get-app-version"),
};

contextBridge.exposeInMainWorld("clipforge", clipforgeApi);
