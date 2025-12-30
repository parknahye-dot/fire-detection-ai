// electron/preload.cjs
const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('windowAPI', {
  minimize: () => ipcRenderer.send('window:minimize'),
  maximize: () => ipcRenderer.send('window:maximize'),
  close: () => ipcRenderer.send('window:close'),

  onMaximize: (callback) => ipcRenderer.on('window:maximized', callback),
  onUnmaximize: (callback) => ipcRenderer.on('window:unmaximized', callback)
})