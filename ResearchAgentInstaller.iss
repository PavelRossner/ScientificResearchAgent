; ================================================
; Scientific Research Agent Installer
; ================================================

#define MyAppName "Scientific Research Agent"
#define MyAppVersion "5.5"
#define MyAppPublisher "Pavel Rossner"
#define MyAppExeName "ResearchAgent.exe"


[Setup]

AppId={{70BA6A10-7187-4E10-BBCC-DF0320296A7F}}

AppName={#MyAppName}

AppVersion={#MyAppVersion}

AppPublisher={#MyAppPublisher}

DefaultDirName={autopf}\Scientific Research Agent

DefaultGroupName={#MyAppName}

OutputDir=installer

OutputBaseFilename=ScientificResearchAgentSetup

Compression=lzma2

SolidCompression=yes

WizardStyle=modern

PrivilegesRequired=admin

ArchitecturesInstallIn64BitMode=x64


; ================================================
; FILES
; ================================================

[Files]

Source: "publish\*"; \
    DestDir: "{app}"; \
    Flags: recursesubdirs createallsubdirs ignoreversion


; ================================================
; START MENU SHORTCUT
; ================================================

[Icons]

Name: "{group}\Scientific Research Agent"; \
    Filename: "{app}\ResearchAgent.exe"

Name: "{group}\Uninstall Scientific Research Agent"; \
    Filename: "{uninstallexe}"


; ================================================
; DESKTOP SHORTCUT
; ================================================

Name: "{autodesktop}\Scientific Research Agent"; \
    Filename: "{app}\ResearchAgent.exe"; \
    Tasks: desktopicon


; ================================================
; OPTIONAL TASKS
; ================================================

[Tasks]

Name: "desktopicon"; \
    Description: "Create a desktop shortcut"; \
    GroupDescription: "Additional shortcuts:"; \
    Flags: unchecked


; ================================================
; RUN APPLICATION
; ================================================

[Run]

Filename: "{app}\ResearchAgent.exe"; \
    Description: "Launch Scientific Research Agent"; \
    Flags: nowait postinstall skipifsilent