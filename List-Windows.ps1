Write-Host "Open window titles:"
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class WinEnum {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
}
"@
[WinEnum]::EnumWindows({ param($hWnd, $lParam)
    if ([WinEnum]::IsWindowVisible($hWnd)) {
        $sb = New-Object System.Text.StringBuilder 1024
        [void][WinEnum]::GetWindowText($hWnd, $sb, $sb.Capacity)
        $title = $sb.ToString()
        if ($title.Trim().Length -gt 0) { Write-Host "- $title" }
    }
    return $true
}, [IntPtr]::Zero) | Out-Null
