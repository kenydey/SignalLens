; Inno Setup 脚本：把 PyInstaller 单文件输出打成 Windows 安装程序
[Setup]
AppId={{7E1D2C64-5A7B-4F19-9B3E-6C2A9D1F4E27}
AppName=见微 SignalLens
AppVersion=0.1.0
AppPublisher=SignalLens
DefaultDirName={autopf}\SignalLens
DefaultGroupName=见微 SignalLens
OutputDir=dist\installer
OutputBaseFilename=SignalLens-Setup-0.1.0
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
DisableProgramGroupPage=yes

[Files]
Source: "dist\SignalLens.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\见微 SignalLens"; Filename: "{app}\SignalLens.exe"
Name: "{autodesktop}\见微 SignalLens"; Filename: "{app}\SignalLens.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"

[Run]
Filename: "{app}\SignalLens.exe"; Description: "启动 见微 SignalLens"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
