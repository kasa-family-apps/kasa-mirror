// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
// The `kasamirror` command of a Setup installation. It starts "..\KASA Mirror.exe" with the rest of its own command line exactly as it was written, hands over standard input, output and
// error, waits, and ends with the same exit code. A command file (.cmd) cannot do this: cmd.exe reads the line first and takes & | < > ^ % in a text as its own signs.
// Compiled by packaging/kasamirror.spec with the C# compiler that is part of Windows (.NET Framework 4).
using System;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;

[assembly: AssemblyTitle("KASA Mirror command")]
[assembly: AssemblyProduct("KASA Mirror")]
[assembly: AssemblyCompany("KASA Family Apps")]
[assembly: AssemblyCopyright("Copyright (C) 2026 KASA Family Apps (Emre Doğan). GPL-3.0-or-later")]

static class Command
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct StartupInfo
    {
        public int size; public string reserved, desktop, title;
        public int x, y, width, height, columns, rows, fill, flags;
        public short show, reservedSize; public IntPtr reservedData, input, output, error;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct ProcessInfo { public IntPtr process, thread; public int processId, threadId; }

    [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateProcessW(string program, StringBuilder line, IntPtr processRights, IntPtr threadRights, bool inherit, int flags, IntPtr environment, string folder, ref StartupInfo startup, out ProcessInfo made);
    [DllImport("kernel32")] static extern IntPtr GetStdHandle(int which);
    [DllImport("kernel32")] static extern bool SetHandleInformation(IntPtr handle, int mask, int flags);
    [DllImport("kernel32")] static extern int WaitForSingleObject(IntPtr handle, int milliseconds);
    [DllImport("kernel32")] static extern bool GetExitCodeProcess(IntPtr process, out int code);

    // What follows the program's own name in a command line, untouched.
    static string Rest(string line)
    {
        int i = 0;
        for (bool quoted = false; i < line.Length && (quoted || (line[i] != ' ' && line[i] != '\t')); i++)
            if (line[i] == '"') quoted = !quoted;
        return line.Substring(i);
    }

    static IntPtr Handed(int which)
    {
        IntPtr handle = GetStdHandle(which);
        SetHandleInformation(handle, 1, 1);          // HANDLE_FLAG_INHERIT
        return handle;
    }

    static int Main()
    {
        string program = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, @"..\KASA Mirror.exe"));
        StartupInfo startup = new StartupInfo();
        startup.size = Marshal.SizeOf(typeof(StartupInfo));
        startup.flags = 0x100;                       // STARTF_USESTDHANDLES
        startup.input = Handed(-10);
        startup.output = Handed(-11);
        startup.error = Handed(-12);
        ProcessInfo made;
        if (!CreateProcessW(program, new StringBuilder("\"" + program + "\"" + Rest(Environment.CommandLine)), IntPtr.Zero, IntPtr.Zero, true, 0, IntPtr.Zero, null, ref startup, out made))
        {
            Console.Error.WriteLine("KASA Mirror could not be started (Windows error " + Marshal.GetLastWin32Error() + ").");
            return 2;
        }
        WaitForSingleObject(made.process, -1);
        int code;
        return GetExitCodeProcess(made.process, out code) ? code : 2;
    }
}
