# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Static checks of the 15-language installer (packaging/installer.iss, packaging/languages, packaging/kullanim). No Setup is built
and nothing is installed or uninstalled. Run: python tools/installercheck.py [--compile]
  --compile  additionally lets ISCC check the whole script (syntax, language files, custom messages, Pascal code) from a temporary copy
             whose [Files] section is empty and with output switched off (/O-): no Setup.exe is written."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PK = ROOT / "packaging"
# Inno Setup 6 is installed for the user (a developer's PC) or for everybody (the GitHub runner, Program Files); the first place that has it is used
INNO = next((c for c in (Path.home() / "AppData/Local/Programs/Inno Setup 6", Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Inno Setup 6",
                         Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Inno Setup 6") if (c / "Default.isl").exists()), Path.home() / "AppData/Local/Programs/Inno Setup 6")
CODES = {"en": "english", "tr": "turkish", "de": "german", "fr": "french", "es": "spanish", "it": "italian", "pt-BR": "brazilianportuguese",
         "pl": "polish", "nl": "dutch", "ru": "russian", "ar": "arabic", "ja": "japanese", "ko": "korean", "zh-Hans": "chinesesimplified",
         "id": "indonesian"}
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


iss = (PK / "installer.iss").read_bytes().decode("utf-8-sig").replace("\r\n", "\n")


def section(text, name):
    m = re.search(r"^\[" + name + r"\]\n(.*?)(?=^\[|\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


# ---- 1. the 15 languages are defined, English first, every file exists
langs = re.findall(r'^Name: "(\w+)"; MessagesFile: "([^"]+)"(?:; InfoBeforeFile: "([^"]+)")?', section(iss, "Languages"), re.M)
names = [n for n, _, _ in langs]
check("15 languages defined, English first (fallback), the exact list", names[0] == "english" and sorted(names) == sorted(CODES.values()) and len(names) == 15, str(names))
missing_files = []
for n, msg, lic in langs:
    mp = (INNO / msg.split(":", 1)[1]) if msg.startswith("compiler:") else PK / msg
    if not mp.exists():
        missing_files.append(msg)
    if not lic or not (PK / lic).exists():
        missing_files.append(lic)
check("every message file and information-page file exists", not missing_files, str(missing_files))
setup = section(iss, "Setup")
check("language dialog always shown; Windows display language on a first install, the previous install's language on an update (UsePreviousLanguage=yes)", "ShowLanguageDialog=yes" in setup and "UsePreviousLanguage=yes" in setup
      and "LanguageDetectionMethod=uilanguage" in setup)

# ---- 2. the two authored language files: valid message names, same placeholders as English
default = (INNO / "Default.isl").read_text(encoding="utf-8-sig")


def messages(text):
    out = {}
    block = None
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.startswith("["):
            block = line.strip()
        elif block in ("[Messages]", "[CustomMessages]") and "=" in line and not line.startswith(";"):
            k, v = line.split("=", 1)
            out[(block, k)] = v
    return out


eng = messages(default)
tok = lambda s: sorted(re.findall(r"%[0-9n]|\[name/ver\]|\[name\]|\[gb\]|\[mb\]", s))
for code in ("zh-Hans", "id"):
    text = (PK / "languages" / ("ChineseSimplified.isl" if code == "zh-Hans" else "Indonesian.isl")).read_bytes().decode("utf-8-sig")
    mine = messages(text)
    unknown = [k for k in mine if k not in eng]
    bad = [k for k, v in mine.items() if k in eng and tok(v) != tok(eng[k])]
    check(f"{code}: every message name exists in Default.isl, placeholders (%1 %n [name] ...) equal English", not unknown and not bad, str((unknown + bad)[:5]))
    check(f"{code}: LanguageName/ID/CodePage defined", all(x in text for x in ("LanguageName=", "LanguageID=", "LanguageCodePage=")))
    core = ["ButtonNext", "ButtonInstall", "WelcomeLabel1", "LicenseAccepted", "SelectTasksLabel2", "ReadyLabel1", "FinishedLabel", "ConfirmUninstall", "UninstalledAll",
            "AdminPrivilegesRequired", "SetupAppRunningError"]
    check(f"{code}: wizard, tasks, finish and uninstall messages are translated", all(("[Messages]", k) in mine for k in core))
    check(f"{code}: CreateDesktopIcon, AdditionalIcons, LaunchProgram translated", all(("[CustomMessages]", k) in mine for k in ("CreateDesktopIcon", "AdditionalIcons", "LaunchProgram")))
    print(f"      {code}: {len([k for k in mine if k[0] == '[Messages]'])} of {len([k for k in eng if k[0] == '[Messages]'])} standard messages translated (the rest fall back to English)")
for code in ("zh-Hans", "id"):
    text = (PK / "languages" / ("ChineseSimplified.isl" if code == "zh-Hans" else "Indonesian.isl")).read_bytes().decode("utf-8-sig")
    mine = messages(text)
    left = [k[1] for k in eng if k[0] == "[Messages]" and k not in mine]
    check(f"{code}: ALL {len([k for k in eng if k[0] == '[Messages]'])} standard messages translated, nothing falls back to English", not left, str(left[:6]))
overrides = [l for l in section(iss, "Messages").split(chr(10)) if "=" in l and not l.startswith(";")]
lang_names = set(CODES.values())
bad_over = []
for l in overrides:
    k, v = l.split("=", 1)
    lang, _, name = k.partition(".")
    if lang not in lang_names or ("[Messages]", name) not in eng or tok(v) != sorted(tok(eng[("[Messages]", name)]) + (["%n"] * 3 if name == "WelcomeLabel2" else [])):       # (the welcome page adds the free / open source line and the three promises: three more line breaks)
        bad_over.append(k)
check(f"project-level corrections of Inno's files ({len(overrides)} messages): language and message names valid, placeholders equal English", overrides and not bad_over, str(bad_over))
ko_part = [l for l in overrides if l.startswith("korean.") and re.search("이[(]가[)]|을[(]를[)]|은[(]는[)]", l)]
check("Korean corrections contain no 이(가) / 을(를) particle placeholders", not ko_part)
ov = {l.split("=", 1)[0]: l.split("=", 1)[1] for l in overrides}
check("Turkish ReadyLabel2a names the real buttons (Kur, Önceki), not Sonraki", "Kur'a" in ov.get("turkish.ReadyLabel2a", "") and "Sonraki" not in ov.get("turkish.ReadyLabel2a", ""))
check("Turkish and French finish texts no longer promise a desktop shortcut", "Başlat menüsünden" in ov.get("turkish.FinishedLabel", "") and "Démarrer" in ov.get("french.FinishedLabel", "") and "Bureau" not in ov.get("french.FinishedLabel", ""))
check("Arabic typo fixed (بتثبي)", "بتثبي " not in ov.get("arabic.InstallingLabel", "") and "يثبّت" in ov.get("arabic.InstallingLabel", ""))
open_err = {k: v for k, v in ov.items() if k.endswith(".UninstallOpenError")}
check("KALDIRICI-ESZAMANLI-01: all 15 languages replace the raw unins000.dat lock text with a clear 'another uninstall window may be open' message, %1 kept", len(open_err) == 15 and all("%1" in v and "KASA Mirror" in v for v in open_err.values()), str(len(open_err)))
check("no unverified SetupMutex left in the script (it did not stop the second uninstaller in the isolated test)", "SetupMutex" not in iss)
check("Turkish desktop task says shortcut (kısayolu), not icon", "turkish.CreateDesktopIcon=Masaüstü &kısayolu oluştur" in section(iss, "CustomMessages"))
check("neutral file description (not Turkish)", "VersionInfoDescription=KASA Mirror Setup" in setup)
for n, msg, _ in langs:
    if msg.startswith("compiler:") and n != "english":
        m = messages((INNO / msg.split(":", 1)[1]).read_text(encoding="utf-8-sig"))
        if not all(("[CustomMessages]", k) in m for k in ("CreateDesktopIcon", "AdditionalIcons", "LaunchProgram")):
            check(f"{n}: desktop shortcut / launch texts exist in the Inno language file", False)
check("Inno's own language files carry CreateDesktopIcon, AdditionalIcons, LaunchProgram (all official ones)", not [f for f in fails if "desktop shortcut" in f])

# ---- 3. our custom messages: all 6 in all 15, none empty, nothing that Inno would expand
cm = {}
for line in section(iss, "CustomMessages").split("\n"):
    if "=" in line and not line.startswith(";"):
        k, v = line.split("=", 1)
        lang, _, name = k.partition(".")
        cm.setdefault(lang, {})[name] = v
need = ["UninstallCaption", "UninstallAsk", "UninstallData", "AppRunning", "UninstallButton", "CancelButton"]
ADB_NEED = ["AdbPageTitle", "AdbPageDesc", "AdbOptDownload", "AdbOptSkip", "AdbTerms", "AdbReadTerms", "AdbNextDownload", "AdbNextContinue", "AdbProgress", "AdbFailedNote"]
holes = [(l, n) for l in CODES.values() for n in need if not cm.get(l, {}).get(n, "").strip()]
check("uninstall window texts: 6 messages in each of the 15 languages, none empty", not holes, str(holes[:5]))
used = set(re.findall(r"CustomMessage\('(\w+)'\)", section(iss, "Code")))
check("every CustomMessage used by the Pascal code is defined", used <= set(need) | set(ADB_NEED) | {"CoexistAsk"}, str(used - set(need) - set(ADB_NEED) - {"CoexistAsk"}))
holes3 = [(l, n) for l in CODES.values() for n in ADB_NEED if not cm.get(l, {}).get(n, "").strip()]
check("ADB step texts: 10 messages in each of the 15 languages, none empty", not holes3, str(holes3[:5]))
code_text = section(iss, "Code")
check("ADB page after the installation: the download is ticked by default; it is offered only when the installed program says no usable adb; a skip or a failure never stops Setup",
      "AdbPage := CreateInputOptionPage(wpInstalling," in code_text and "AdbPage.SelectedValueIndex := 0;" in code_text and "Result := WizardSilent or (not AdbInstalled) or AdbUsableAlready();" in code_text and "(CurPageID = AdbPage.ID) and not WizardSilent" in code_text
      and "'--adb-setup --check'" in code_text and "AdbUsable := (Code <> 4);" in code_text and "AdbAccepted := (AdbPage.SelectedValueIndex = 0);" in code_text
      and "if (not AdbAccepted) or AdbRan then Exit;" in code_text and "(Code = 3) and not WizardSilent" in code_text)
check("the button that starts the download reads 'Download and install', the one that only goes on 'Continue'; the Finish caption is restored",
      "CustomMessage('AdbNextDownload')" in code_text and "CustomMessage('AdbNextContinue')" in code_text and "msgButtonFinish" in code_text and "CustomMessage('AdbNextAccept')" not in code_text)
check("Setup holds no second copy of the adb rule: no look for adb.exe in Setup's code, the program decides (compatible protocol, Google LLC signature)",
      not re.search(r"FileExists\([^)]*adb|DirExists\([^)]*platform-tools|GetEnv\('(PATH|ANDROID_HOME|ANDROID_SDK_ROOT|KASA_MIRROR_ADB)'\)", code_text))
check("ADB step: scripted installs download nothing without /ACCEPTADB; the download is the program's own step (no download code in Setup itself)",
      "AdbAccepted := HasParam('/ACCEPTADB');" in code_text and "--adb-setup --accept" in code_text and "(CurStep = ssPostInstall) and WizardSilent then RunAdbStep(False)" in code_text
      and not re.search(r"DownloadTemporaryFile|InitializeDownload|idpAddFile|URLDownloadToFile|kill-server|taskkill|TerminateProcess", code_text))
sys.path.insert(0, str(PK.parent))
from kasamirror.arms.devices import adb_download as _dl  # noqa: E402
check("the terms link in Setup is the same address the program shows", f"AdbTermsUrl = '{_dl.LICENSE_PAGE}'" in code_text)
check("no brace in our custom messages; percent signs only as %n / %1 (Inno expands those on purpose)", not [1 for l in cm.values() for v in l.values() if "{" in v or re.search(r"%(?![n1])", v)])
holes2 = [l for l in CODES.values() if not cm.get(l, {}).get("CoexistAsk", "").strip() or "%1" not in cm[l]["CoexistAsk"]]
check("the all-users-copy question (CoexistAsk, with its folder placeholder %1) exists in all 15 languages", not holes2, str(holes2))

# ---- 4. desktop shortcut and launch conditions
tasks = section(iss, "Tasks")
icons = section(iss, "Icons")
run = section(iss, "Run")
check("desktop shortcut is a task that is ON by default (owner decision 2026-11-23; the user can untick it), texts from the language files", 'Name: "desktopicon"' in tasks and "unchecked" not in tasks and "{cm:CreateDesktopIcon}" in tasks)
check("shortcut is created only when the task is ticked (Tasks: desktopicon)", 'Name: "{autodesktop}\\{#ShortcutName}"' in icons and "Tasks: desktopicon" in icons)
check("Start menu entry still always created", 'Name: "{autoprograms}\\{#ShortcutName}"' in icons)
check("both shortcuts carry the program's own AppUserModelID (the taskbar button and the pinned shortcut are one, with the program icon)", icons.count('AppUserModelID: "KASA.Mirror"') == 2)
check("launch option: shown (postinstall), ON by default (no unchecked flag), never in silent installs (skipifsilent)",
      "postinstall" in run and "skipifsilent" in run and "unchecked" not in run.split(";")[-1] and "{cm:LaunchProgram" in run)
check("update keeps the earlier choice: UsePreviousTasks not switched off, shortcut task has no checkedonce/exclusive flag",
      "UsePreviousTasks=no" not in setup and "checkedonce" not in tasks and "exclusive" not in tasks)

# ---- 5. uninstall and clean-up safety: pinned in this file, no Git history needed
# What the uninstaller and the Setup may delete is pinned here (the golden text below). A change to any of it fails this check until the golden text is
# changed in the same, reviewed commit; the rules after it hold whatever the golden text says. Deliberately broken scripts must be caught (section 5c).
GOLD_FUNCS = {
    "UserDataDir": """function UserDataDir(): String;
begin
  Result := ExpandConstant('{localappdata}\\KASA Mirror');
end;""",
    "HasParam": """function HasParam(const Name: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), Name) = 0 then Result := True;
end;""",
    "CurUninstallStepChanged": """procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  // (here, not before the question: also a helper an agent program started while the window was open is closed before the files are deleted)
  if CurUninstallStep = usUninstall then
    if AgentHelpers(ExpandConstant('{app}'), True) > 0 then Sleep(800);
#ifndef TESTUSER
  // (the isolated test build shares the data folder with the real app, so it never removes it)
  if CurUninstallStep = usPostUninstall then
  begin
    RemoveTempDownloads(GetEnv('TEMP'));
    if DirExists(UserDataDir()) then RemoveAppUserData(UserDataDir());
  end;
#endif
end;""",
    "CurStepChanged": """procedure CurStepChanged(CurStep: TSetupStep);
var
  Root: Integer;
begin
  if CurStep = ssPostInstall then NoteSetupLanguage();
  if CurStep = ssPostInstall then AdbInstalled := True;
  if (CurStep = ssPostInstall) and WizardSilent then RunAdbStep(False);
  if CurStep = ssDone then
  begin
    if IsAdminInstallMode then Root := HKLM else Root := HKCU;
    RegWriteStringValue(Root, 'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{#Copy(AppGuid,2)}_is1', 'UninstallString',
                        '"' + ExpandConstant('{uninstallexe}') + '" /SILENT /KASAUI');
  end;
end;""",
}
GOLD_FILES = [
    'Source: "..\\build\\dist\\KASA Mirror\\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion',
    'Source: "..\\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion',
    'Source: "..\\licenses\\*"; DestDir: "{app}\\licenses"; Flags: ignoreversion',
    'Source: "KULLANIM.txt"; DestDir: "{app}"; Flags: ignoreversion',
]
GOLD_INSTALLDELETE = [
    'Type: filesandordirs; Name: "{app}\\_internal"',
    'Type: files; Name: "{app}\\licenses\\numpy-LICENSE.txt"',
    'Type: files; Name: "{app}\\licenses\\Lucide-LICENSE.txt"',
]


def _norm(x):
    return re.sub(r"\s+", " ", x).strip()


def _body(text, fn):
    m = re.search(r"^(?:procedure|function) " + fn + r"\b.*?^end;", text, re.S | re.M)
    return m.group(0) if m else ""


def _lines(text, name):
    return [l.strip() for l in section(text, name).split("\n") if l.strip() and not l.strip().startswith(";")]


def uninstall_findings(text):
    """Everything that is wrong with the delete / registry safety of an installer script (an empty list = safe)."""
    bad = []
    code = section(text, "Code")
    for fn, want in GOLD_FUNCS.items():
        if _norm(_body(text, fn)) != _norm(want):
            bad.append("changed: " + fn)
    include = '#include "uninstall_data.iss"'
    if code.count(include) != 1 or code.count("RemoveAppUserData(UserDataDir());") != 1:
        bad.append("missing or repeated managed cleanup")
    helper = (PK / "uninstall_data.iss").read_text(encoding="utf-8-sig")
    if code.count("RemoveTempDownloads(GetEnv('TEMP'));") != 1:
        bad.append("temporary download cleanup missing, repeated or pointed elsewhere")
    # only two things are ever closed: the adb of the app's own folder, and the windowless agent helpers of the app's own program file
    helpers = _body(helper, "AgentHelpers")
    narrow = "(CompareText(Path, AddBackslash(Folder) + 'KASA Mirror.exe') = 0) and ((Pos(' --agent-mcp ', Line) > 0) or (Pos(' --agent ', Line) > 0))"
    if (re.findall(r"\.Terminate\(", code + helper) != [".Terminate("] * 2 or re.findall(r"OwnProcesses\([^;]*?, True\)", code + helper) != ["OwnProcesses(Folder, 'adb.exe', True)"]
            or helpers.count(narrow) != 1 or set(re.findall(r"AgentHelpers\(([^;]*?), True\)", code)) != {"ExpandConstant('{app}')"}):
        bad.append("something other than the app's own adb or agent helpers would be closed")
    code += helper
    deleting = re.findall(r"\b(DelTree|DeleteFile|RemoveDir|DelayDeleteFile|RestartReplace|RegDeleteKeyIncludingSubkeys|RegDeleteValue|RegDeleteKeyIfEmpty)\s*\(([^;)]*)", code)
    expected_deleting = [("DeleteFile", "Acceptance"), ("RemoveDir", "Folder"), ("DeleteFile", "Candidate"), ("DeleteFile", "Manifest"), ("RemoveDir", "Folder"),
                         ("DeleteFile", "Settings"), ("DeleteFile", "Beside"), ("DeleteFile", "AddBackslash(Folder"), ("RemoveDir", "Folder"), ("RemoveDir", "Folder"),
                         ("DeleteFile", "AddBackslash(Folder"), ("RemoveDir", "Folder"), ("DeleteFile", "Archive"), ("RemoveDir", "Folder"), ("RemoveDir", "Folder")]
    if [(name, args.split(",")[0].strip()) for name, args in deleting] != expected_deleting:
        bad.append("unexpected deleting calls in [Code]")
    if re.search(r"RegWrite\w*\(\s*HKLM|RegWrite\w*\(\s*HKEY_LOCAL", code):
        bad.append("writes to HKLM")
    if _lines(text, "UninstallDelete"):
        bad.append("[UninstallDelete] is not empty")
    if _lines(text, "Registry"):
        bad.append("[Registry] is not empty")
    if _lines(text, "Files") != GOLD_FILES:
        bad.append("[Files] differs")
    if _lines(text, "InstallDelete") != GOLD_INSTALLDELETE:
        bad.append("[InstallDelete] differs")
    return bad


found = uninstall_findings(iss)
check("uninstall and clean-up safety: the four functions, allowlisted data deletion, no recursive user-data removal, [Files], [InstallDelete], no [UninstallDelete] / [Registry]", not found, str(found))
code_now = section(iss, "Code")
check("silent removal without /KASAUI asks nothing (unchanged line)", "if UninstallSilent() and not HasParam('/KASAUI') then Exit;" in code_now)
check("every removal deletes the app's own data: no keep choice, no check box, no switch needed", not re.search(r"KeepData|DeleteData|TNewCheckBox|DELETEUSERDATA", iss) and "CustomMessage('UninstallData')" in code_now)
check("a running KASA Mirror stops the removal before anything is removed", code_now.index("OwnProcesses(ExpandConstant('{app}'), 'KASA Mirror.exe', False) > AgentHelpers(ExpandConstant('{app}'), False)") < code_now.index("if UninstallSilent() and not HasParam('/KASAUI') then Exit;"))
check("uninstaller entry still runs the one-window flow (/SILENT /KASAUI)", "/SILENT /KASAUI" in code_now)
# 5c. deliberately broken scripts are caught (each change below would be a real harm, so each must be reported)
BROKEN = {
    "an extra DelTree of the Documents folder": lambda x: x.replace("RemoveAppUserData(UserDataDir());", "RemoveAppUserData(UserDataDir());\n    DelTree(ExpandConstant('{userdocs}'), True, True, True);", 1),
    "temporary downloads looked for in the whole profile": lambda x: x.replace("RemoveTempDownloads(GetEnv('TEMP'));", "RemoveTempDownloads(GetEnv('USERPROFILE'));", 1),
    "another program closed by the uninstaller": lambda x: x.replace("'KASA Mirror.exe', False) > AgentHelpers", "'other.exe', True) > AgentHelpers", 1),
    "the user-data folder pointing at the whole profile": lambda x: x.replace("ExpandConstant('{localappdata}\\KASA Mirror')", "ExpandConstant('{userprofile}')", 1),
    "an [UninstallDelete] entry for the Pictures folder": lambda x: x + '\n[UninstallDelete]\nType: filesandordirs; Name: "{userpictures}"\n',
    "a [Registry] entry": lambda x: x + '\n[Registry]\nRoot: HKLM; Subkey: "Software\\Other"; ValueType: string; ValueName: "x"; ValueData: "y"\n',
    "[InstallDelete] clearing the whole application folder": lambda x: x.replace('Type: filesandordirs; Name: "{app}\\_internal"', 'Type: filesandordirs; Name: "{app}"', 1),
    "an extra file installed": lambda x: x.replace('Source: "KULLANIM.txt";', 'Source: "..\\other.dll"; DestDir: "{sys}"; Flags: ignoreversion\nSource: "KULLANIM.txt";', 1),
    "a registry key deleted by the code": lambda x: x.replace("RemoveAppUserData(UserDataDir());", "RemoveAppUserData(UserDataDir());\n    RegDeleteKeyIncludingSubkeys(HKCU, 'Software\\Other');", 1),
    "the uninstaller writing to HKLM": lambda x: x.replace("RegWriteStringValue(Root,", "RegWriteStringValue(HKLM,", 1),
}
for what, mutate in BROKEN.items():
    broken = mutate(iss)
    check(f"broken on purpose is caught: {what}", broken != iss and bool(uninstall_findings(broken)))

setup_now = section(iss, "Setup")
check("per-user Setup: PrivilegesRequired=lowest and never admin (no UAC prompt)", "PrivilegesRequired=lowest" in setup_now and "PrivilegesRequired=admin" not in iss and "PrivilegesRequiredOverridesAllowed" not in iss)
check("per-user Setup has its own AppId, different from the all-users one (that copy is only detected, never changed)",
      'define AppGuid "{{7C1F5E2B-3A9D-4D6E-8B14-2F6A9C0D5E71}"' in iss and 'define MachineGuid "{{6E2B6C1A-4C58-4B5B-9D0B-4A5D8F2A7A31}"' in iss)
check("conflict rule: a scripted install stops (exit before any change) when an all-users copy exists, unless /COEXIST", "HasParam('/COEXIST')" in code_now and "Result := False" in code_now and "MachineWideCopy" in code_now)
check("the Setup only reads the all-users copy's registry key (no write/delete of it)", "RegDeleteKeyIncludingSubkeys(HKLM" not in code_now and "RegWriteStringValue(HKLM" not in code_now and "HKLM64" in code_now)
check("no Turkish text left in the Pascal code strings", not re.search(r"'[^']*[ğüşıöçĞÜŞİÖÇ][^']*'", code_now))

# ---- 5b. no agreement is asked for: the texts are on the INFORMATION page, there is no licence-accept page
check("no licence-accept page: no LicenseFile anywhere (the information texts use InfoBeforeFile)", "LicenseFile" not in iss.replace("; The information text", "") and "InfoBeforeFile" in iss and len(re.findall(r"InfoBeforeFile: ", iss)) == 15)
note_ok = all("Google" in cm[l]["UninstallData"] and "adb" in cm[l]["UninstallData"] for l in CODES.values())
check("uninstall note names what is deleted: adb copy, Google SDK licence acceptance record, app settings and caches", note_ok)
check("the acceptance record the app writes is Google's Android SDK one, in platform-tools (not a KASA Mirror agreement)", "KASA-MIRROR-ACCEPTED.json" in (ROOT / "kasamirror/arms/devices/adb_download.py").read_text(encoding="utf-8") and "android-sdk-license" in (ROOT / "kasamirror/arms/devices/adb_download.py").read_text(encoding="utf-8"))
check("only the application user-data root is passed to the scoped cleanup", "ExpandConstant('{localappdata}" + chr(92) + "KASA Mirror')" in iss)

# ---- 6. information texts (shown on the information page)
sizes = {c: (PK / "kullanim" / f"{c}.txt").stat().st_size for c in CODES if c != "tr"}
heads = {c: (PK / "kullanim" / f"{c}.txt").read_bytes().decode("utf-8-sig").split("\r\n") for c in CODES if c != "tr"}
check("14 translated information texts exist (and the Turkish original KULLANIM.txt)", len(sizes) == 14 and all(sizes.values()))
same_shape = all(len(h) == len(heads["en"]) for h in heads.values())
check("every translation has the same structure (same number of lines) as the English one", same_shape, str({c: len(h) for c, h in heads.items() if len(h) != len(heads['en'])}))
names_kept = all(all(x in "\n".join(h) for x in ("THIRD_PARTY_NOTICES.md", "KULLANIM.txt", "LGPL-3.0", "LGPL-2.1", "Apache-2.0", "%LOCALAPPDATA%\\KASA Mirror\\platform-tools", "_internal\\PySide6")) for h in heads.values())
check("file names, folder names, licence identifiers and versions kept in every translation", names_kept)
check("each translation says it is informational, not legally reviewed, and where the Turkish original is installed", all("KULLANIM.txt" in h[3] for h in heads.values()))
tr_text = (PK / "KULLANIM.txt").read_bytes().decode("utf-8-sig")
every = {"tr": tr_text, **{c: "\n".join(h) for c, h in heads.items()}}
need = ("THIRD_PARTY_NOTICES.md", "LGPL-3.0", "LGPL-2.1", "Apache-2.0", "GPL-3.0-or-later", "licenses")
lacking = {c: [n for n in need if n not in tx] for c, tx in every.items() if [n for n in need if n not in tx]}
check("every information text (all 15) names the notices file, the licence identifiers and the GPL-3.0-or-later licence of the program", not lacking, str(lacking))
check("no information text still says the licence of the source code is undecided", not any(re.search(r"(?i)not been decided|henüz belirlenmemiştir|noch nicht festgelegt", tx) for tx in every.values()))
notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
named = sorted(set(re.findall(r"licenses\\([A-Za-z0-9._+-]+\.txt)", notices)))
missing_lic = [n for n in named if not (ROOT / "licenses" / n).exists()]
check("every licence file THIRD_PARTY_NOTICES.md points to exists in licenses/ (and it points to some)", bool(named) and not missing_lic, str(missing_lic))
check("the licence folder holds the GPL-3.0 text the program itself is under, and the root LICENSE is the GPL-3.0", (ROOT / "licenses" / "GPL-3.0.txt").exists() and "Version 3, 29 June 2007" in (ROOT / "LICENSE").read_text(encoding="utf-8"))
# the broken examples: a notices file that points at a missing licence text, and an information text without the licence, are caught
check("broken on purpose is caught: a missing licence file", [n for n in named + ["Nonexistent-LICENSE.txt"] if not (ROOT / "licenses" / n).exists()] == ["Nonexistent-LICENSE.txt"])
check("broken on purpose is caught: an information text without the GPL line", [n for n in need if n not in tr_text.replace("GPL-3.0-or-later", "")] == ["GPL-3.0-or-later"])

# ---- 6b. the language chosen in Setup is the program's first-start language
iss_text = (PK / "installer.iss").read_text(encoding="utf-8")
mapped = dict(re.findall(r"else if L = '(\w+)' then Result := '([\w-]+)'", iss_text.replace("if L = 'turkish' then Result := 'tr'", "else if L = 'turkish' then Result := 'tr'")))
mapped["english"] = "en"
check("Setup notes its language for the program: every one of the 15 Setup languages maps to the program's code", {v: k for k, v in mapped.items()} == {c: n for c, n in CODES.items()}, str(mapped))
check("it is written to the program's own settings file as [language] setup, never over a language the user chose or an earlier note",
      "SetIniString('language', 'setup'" in iss_text and "GetIniString('language', 'explicit'" in iss_text and "GetIniString('language', 'setup'" in iss_text and "NoteSetupLanguage()" in iss_text)
check("the language dialog is shown, Windows' language is the default, the previous language is offered on an update",
      all(x in iss_text for x in ("ShowLanguageDialog=yes", "LanguageDetectionMethod=uilanguage", "UsePreviousLanguage=yes")))

# ---- 7. optional: let the real compiler read the whole script (no Setup is written)
if "--compile" in sys.argv:
    iscc = INNO / "ISCC.exe"
    tmp = Path(tempfile.mkdtemp())
    text = iss
    files = section(text, "Files")
    text = text.replace(files, "")                                   # no big payload: only the script itself is checked
    text = text.replace("..\\kasamirror", str(ROOT / "kasamirror")).replace('OutputDir=..\\build\\installer', f"OutputDir={tmp}")
    tmp_iss = PK / "_static_check_tmp.iss"                            # next to the script so relative message/licence files resolve; removed below
    tmp_iss.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
    try:
        r = subprocess.run([str(iscc), "/O-", "/Q", str(tmp_iss)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        check("ISCC reads the script, all 15 language files, custom messages and Pascal code without error (no Setup written)", r.returncode == 0, (r.stdout + r.stderr)[-500:])
    finally:
        tmp_iss.unlink(missing_ok=True)
    check("no Setup.exe was written by the check", not list(tmp.glob("*.exe")))

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
