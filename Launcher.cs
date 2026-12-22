using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
[assembly: System.Reflection.AssemblyTitle("PFPlayer")]
[assembly: System.Reflection.AssemblyProduct("PFPlayer")]
class Launcher {
    [STAThread] static void Main(string[] args) {
        string root = Directory.GetParent(AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\')).FullName;
        try {
            string arg = args.Length == 0 ? "" : " \"" + Path.GetFullPath(args[0]) + "\"";
            Process.Start(new ProcessStartInfo(Path.Combine(root, @".venv\Scripts\pythonw.exe"), "player.py" + arg) {
                WorkingDirectory = root, UseShellExecute = false
            });
        } catch(Exception e) {MessageBox.Show(e.Message, "PFPlayer");}
    }
}
