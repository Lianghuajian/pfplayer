$ErrorActionPreference="Stop"
$exe=Join-Path $PSScriptRoot 'build\PFPlayer.exe'
New-Item -ItemType Directory -Force (Split-Path $exe) | Out-Null
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe "/win32icon:$PSScriptRoot\assets\pf.ico" "/out:$exe" "$PSScriptRoot\Launcher.cs"
if ($LASTEXITCODE) {throw 'Build failed'}
$classes=[Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\Classes')
$app=$classes.CreateSubKey('Applications\PFPlayer.exe')
$app.SetValue('FriendlyAppName','PFPlayer')
$prog=$classes.CreateSubKey('PFPlayer.Video')
$prog.SetValue('','PFPlayer Video')
foreach($key in @($app,$prog)){
    $key.CreateSubKey('shell\open\command').SetValue('',('"'+$exe+'" "%1"'))
}
foreach($ext in '.mp4','.mkv','.avi','.mov','.webm','.m4v','.flv','.wmv','.ts'){
    $app.CreateSubKey('SupportedTypes').SetValue($ext,'')
    $classes.CreateSubKey("$ext\OpenWithProgids").SetValue('PFPlayer.Video',[byte[]]@(),[Microsoft.Win32.RegistryValueKind]::None)
}
$link=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'PFPlayer.lnk'))
$link.IconLocation="$PSScriptRoot\assets\pf.ico,0"
$link.TargetPath=$exe
$link.WorkingDirectory=$PSScriptRoot
$link.Save()
Add-Type 'using System.Runtime.InteropServices; public class PFNotify { [DllImport("shell32.dll")] public static extern void SHChangeNotify(int a,int b,System.IntPtr c,System.IntPtr d); }'
[PFNotify]::SHChangeNotify(0x08000000,0,[IntPtr]::Zero,[IntPtr]::Zero)
$app.OpenSubKey('shell\open\command').GetValue('')
