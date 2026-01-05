// electron/main.cjs
const { app, BrowserWindow, ipcMain } = require('electron')
const path = require('path')

let win

app.whenReady().then(() => {
  win = new BrowserWindow({
    width: 1200,
    height: 800,
    minWidth: 1000,
    minHeight: 700,
    frame: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs')
    }
  })

  win.loadURL('http://localhost:8000')

  /* ===== 창 상태 이벤트 (여기 위치 중요) ===== */
  win.on('maximize', () => {
    win.webContents.send('window:maximized')
  })

  win.on('unmaximize', () => {
    win.webContents.send('window:unmaximized')
  })
})

/* ===== IPC ===== */
ipcMain.on('window:minimize', () => {
  win.minimize()
})

ipcMain.on('window:maximize', () => {
  win.isMaximized() ? win.unmaximize() : win.maximize()
})

ipcMain.on('window:close', () => {
  win.close()
})