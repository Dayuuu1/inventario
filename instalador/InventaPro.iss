; Instalador de InventaPro (Inno Setup 6). Lo compila build_windows.ps1, que pasa rutas y versión con /D:
;   ISCC.exe /DVersion=1.0.0 /DCarpeta=...\InventaPro /DIcono=...\icon.ico /DSalida=...\dist InventaPro.iss
;
; - Se instala para el usuario actual (sin permisos de administrador) en %LOCALAPPDATA%\Programs\InventaPro;
;   el asistente permite elegir «para todos los usuarios».
; - Opcional: abrir InventaPro al iniciar sesión (lo usual en la PC de la caja).
; - Si el programa está abierto (mutex InventaPro-Abierto) pide cerrarlo antes de actualizar o desinstalar.
; - Al desinstalar NO borra los datos (productos, ventas, compras, kardex) salvo que se confirme dos veces.

#ifndef Version
  #define Version "1.0.0"
#endif
#ifndef Carpeta
  #error Falta /DCarpeta (la carpeta con InventaPro.exe que arma flet pack --onedir)
#endif
#ifndef Salida
  #define Salida "..\dist"
#endif
#ifndef Editor
  #define Editor "Dev_Dayuuu"
#endif

#define Nombre "InventaPro"
#define Exe "InventaPro.exe"

[Setup]
AppId={{671763FF-CA8B-46CB-B36B-1EF4A1C7DF08}
AppName={#Nombre}
AppVersion={#Version}
AppVerName={#Nombre} {#Version}
AppPublisher={#Editor}
AppCopyright=(c) 2026 {#Editor}
VersionInfoVersion={#Version}.0
VersionInfoCompany={#Editor}
VersionInfoDescription=Instalador de {#Nombre}
VersionInfoProductName={#Nombre}
DefaultDirName={autopf}\{#Nombre}
DefaultGroupName={#Nombre}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
WizardSizePercent=110
#ifdef Icono
SetupIconFile={#Icono}
#endif
#ifdef ImagenGrande
WizardImageFile={#ImagenGrande}
#endif
#ifdef ImagenChica
WizardSmallImageFile={#ImagenChica}
#endif
UninstallDisplayIcon={app}\{#Exe}
UninstallDisplayName={#Nombre}
OutputDir={#Salida}
OutputBaseFilename={#Nombre}-{#Version}-instalador
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
AppMutex=InventaPro-Abierto
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=no

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
es.TareaEscritorio=Crear un acceso directo en el escritorio
es.TareaInicio=Abrir InventaPro al iniciar sesión en Windows (recomendado en la PC de la caja)
es.GrupoAccesos=Accesos directos:
es.GrupoInicio=Inicio automático:
es.AbrirAhora=Abrir InventaPro
es.Consejo=Consejo: conecte la lectora de códigos de barras USB (funciona como teclado, sin controlador) y configure la impresora de tickets como impresora de Windows. En Ajustes › Respaldo active la copia diaria en un USB o disco externo.
es.BorrarDatos=¿Borrar también los datos de InventaPro de este equipo (productos, ventas, compras, kardex, clientes, usuarios y ajustes)?%n%nAntes de borrar, exporte un respaldo desde Ajustes › Respaldo y migración.%n%nElija «No» para conservarlos (recomendado).
es.BorrarDatos2=Los datos se borrarán de forma definitiva. ¿Exportó un respaldo y desea continuar?

[Tasks]
Name: "escritorio"; Description: "{cm:TareaEscritorio}"; GroupDescription: "{cm:GrupoAccesos}"
Name: "inicio"; Description: "{cm:TareaInicio}"; GroupDescription: "{cm:GrupoInicio}"; Flags: unchecked

[Files]
Source: "{#Carpeta}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Una actualización no mezcla librerías nuevas con restos de la versión anterior.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#Nombre}"; Filename: "{app}\{#Exe}"; Comment: "Inventario y punto de venta"
Name: "{autodesktop}\{#Nombre}"; Filename: "{app}\{#Exe}"; Tasks: escritorio

[Registry]
Root: HKA; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#Nombre}"; ValueData: """{app}\{#Exe}"""; Flags: uninsdeletevalue; Tasks: inicio

[Run]
Filename: "{app}\{#Exe}"; Description: "{cm:AbrirAhora}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
    WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 + CustomMessage('Consejo');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Datos: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Datos := ExpandConstant('{localappdata}\{#Nombre}');
    if DirExists(Datos) and not UninstallSilent then
      if MsgBox(CustomMessage('BorrarDatos'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        if MsgBox(CustomMessage('BorrarDatos2'), mbError, MB_YESNO or MB_DEFBUTTON2) = IDYES then
          DelTree(Datos, True, True, True);
  end;
end;
