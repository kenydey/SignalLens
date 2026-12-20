; Inno Setup 脚本：把 PyInstaller 输出打成 Windows 安装程序
[Setup]
AppName=SignalLens
AppVersion=0.1.0
DefaultDirName={autopf}\SignalLens
DefaultGroupName=SignalLens
OutputDir=..\dist\installer
OutputBaseFilename=SignalLens-Setup-0.1.0
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "dist\SignalLens\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\见微 SignalLens"; Filename: "{app}\SignalLens.exe"
Name: "{autodesktop}\见微 SignalLens"; Filename: "{app}\SignalLens.exe"

[Run]
Filename: "{app}\SignalLens.exe"; Description: "启动 SignalLens"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
