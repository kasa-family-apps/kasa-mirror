// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
// What removing KASA Mirror deletes besides the program itself (owner decision 2026-12-01: every removal, no choice to keep it): the app's own settings, caches, temporary
// files, the record of the Android SDK licence acceptance and the adb copy the app downloaded itself. Only files the app can recognise as its own are deleted: a junction or
// symbolic link is never followed, an unknown or changed file stays (so do screenshots, recordings and copied files), and no other adb, ~/.android record or shared
// adb log is looked at.

function GetFileAttributes(const Name: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function IsOrdinaryDirectory(const Name: String): Boolean;
var
  Attributes: LongWord;
begin
  Attributes := GetFileAttributes(Name);
  Result := (Attributes <> $FFFFFFFF) and ((Attributes and $410) = $10);
end;

function IsOrdinaryFile(const Name: String): Boolean;
var
  Attributes: LongWord;
begin
  Attributes := GetFileAttributes(Name);
  Result := (Attributes <> $FFFFFFFF) and ((Attributes and $410) = 0);
end;

// The running programs whose file is exactly <Folder>\<Name> (another copy elsewhere is never counted). Stop ends them. Returns how many were found.
function OwnProcesses(const Folder, Name: String; const Stop: Boolean): Integer;
var
  Locator, Service, List, Item: Variant;
  I: Integer;
  Path: String;
begin
  Result := 0;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\cimv2');
    List := Service.ExecQuery('SELECT * FROM Win32_Process WHERE Name = ''' + Name + '''');
    for I := 0 to List.Count - 1 do
    begin
      try
        Item := List.ItemIndex(I);
        if not VarIsNull(Item.ExecutablePath) then
        begin
          Path := Item.ExecutablePath;
          if CompareText(Path, AddBackslash(Folder) + Name) = 0 then
          begin
            Result := Result + 1;
            if Stop then Item.Terminate();
          end;
        end;
      except
        Log('KASA Mirror could not look at or close one running program.');
      end;
    end;
  except
    Log('KASA Mirror could not list the running programs.');
  end;
end;

// An agent program (Claude Code, Codex, ...) keeps a copy of the app running without any window, only to talk to it ("--agent-mcp", or a one-off "--agent" command).
// The person cannot see or close it, so it never counts as "the app is open": Setup and the uninstaller close it themselves. Stop ends them. Returns how many were found.
function AgentHelpers(const Folder: String; const Stop: Boolean): Integer;
var
  Locator, Service, List, Item: Variant;
  I: Integer;
  Path, Line: String;
begin
  Result := 0;
  try
    Locator := CreateOleObject('WbemScripting.SWbemLocator');
    Service := Locator.ConnectServer('.', 'root\cimv2');
    List := Service.ExecQuery('SELECT * FROM Win32_Process WHERE Name = ''KASA Mirror.exe''');
    for I := 0 to List.Count - 1 do
    begin
      try
        Item := List.ItemIndex(I);
        if not VarIsNull(Item.ExecutablePath) and not VarIsNull(Item.CommandLine) then
        begin
          Path := Item.ExecutablePath;
          Line := Item.CommandLine;
          Line := Line + ' ';
          if (CompareText(Path, AddBackslash(Folder) + 'KASA Mirror.exe') = 0) and ((Pos(' --agent-mcp ', Line) > 0) or (Pos(' --agent ', Line) > 0)) then
          begin
            Result := Result + 1;
            if Stop then Item.Terminate();
          end;
        end;
      except
        Log('KASA Mirror could not look at or close one agent helper.');
      end;
    end;
  except
    Log('KASA Mirror could not list the agent helpers.');
  end;
end;

// The adb server the app's own copy started stays running after the app is closed and would keep its files locked: only that one is closed.
procedure CloseOwnAdb(const Folder: String);
var
  I: Integer;
begin
  if OwnProcesses(Folder, 'adb.exe', True) = 0 then Exit;
  for I := 1 to 25 do
  begin
    Sleep(200);
    if OwnProcesses(Folder, 'adb.exe', False) = 0 then Exit;
  end;
  Log('KASA Mirror could not close its own adb.');
end;

procedure RemoveManagedAdb(const Folder: String);
var
  Manifest, Candidate, Expected, Acceptance: String;
  Text: AnsiString;
  Entry: TFindRec;
  AllRemoved: Boolean;
begin
  if not IsOrdinaryDirectory(Folder) then Exit;
  // the record of the licence acceptance goes even when nothing else in the folder can be verified
  Acceptance := AddBackslash(Folder) + 'KASA-MIRROR-ACCEPTED.json';
  if IsOrdinaryFile(Acceptance) and LoadStringFromFile(Acceptance, Text) and (Pos('android-sdk-license', String(Text)) > 0) then
  begin
    if not DeleteFile(Acceptance) then Log('KASA Mirror could not remove its licence acceptance record.');
  end;
  Manifest := AddBackslash(Folder) + 'KASA-MIRROR-FILES.ini';
  if not IsOrdinaryFile(Manifest) or
     (GetIniString('KASA Mirror', 'format', '', Manifest) <> '1') then
  begin
    Log('KASA Mirror kept an ADB directory without a verifiable ownership manifest.');
    RemoveDir(Folder);  // only if empty
    Exit;
  end;

  Candidate := AddBackslash(Folder) + 'adb.exe';
  try
    if IsOrdinaryFile(Candidate) and (CompareText(GetSHA256OfFile(Candidate), GetIniString('Files', 'adb.exe', '', Manifest)) = 0) then
      CloseOwnAdb(Folder);
  except
    Log('KASA Mirror could not check its adb before closing it.');
  end;

  AllRemoved := True;
  if FindFirst(AddBackslash(Folder) + '*', Entry) then
  begin
    try
      repeat
        if (Entry.Attributes and $410) = 0 then
        begin
          Candidate := AddBackslash(Folder) + Entry.Name;
          Expected := GetIniString('Files', Entry.Name, '', Manifest);
          if (Length(Expected) = 64) and (CompareText(Candidate, Manifest) <> 0) then
          begin
            try
              if IsOrdinaryFile(Candidate) and (CompareText(GetSHA256OfFile(Candidate), Expected) = 0) then
              begin
                if not DeleteFile(Candidate) then AllRemoved := False;
              end
              else
                Log('KASA Mirror kept a file that differs from its ADB install record.');
            except
              AllRemoved := False;
              Log('KASA Mirror kept an unreadable ADB file.');
            end;
          end;
        end;
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
  if AllRemoved then DeleteFile(Manifest);
  RemoveDir(Folder);  // only if empty
end;

function IsMirrorSettings(const Name: String): Boolean;
begin
  Result := IsOrdinaryFile(Name) and
    (not IsIniSectionEmpty('language', Name) or not IsIniSectionEmpty('appearance', Name) or
     not IsIniSectionEmpty('window', Name) or not IsIniSectionEmpty('view', Name) or
     not IsIniSectionEmpty('resolution', Name) or not IsIniSectionEmpty('connection', Name) or
     not IsIniSectionEmpty('wireless', Name) or not IsIniSectionEmpty('capture', Name) or
     not IsIniSectionEmpty('recording', Name) or not IsIniSectionEmpty('devices', Name) or
     not IsIniSectionEmpty('updates', Name) or not IsIniSectionEmpty('transfer', Name) or
     not IsIniSectionEmpty('screens', Name) or not IsIniSectionEmpty('multiview', Name));
end;

// settings.ini, its lock file and the half-written copies a stopped program leaves beside it (settings.ini.<6 characters>)
procedure RemoveSettings(const Folder: String);
var
  Settings, Beside: String;
  Entry: TFindRec;
begin
  Settings := AddBackslash(Folder) + 'settings.ini';
  if IsMirrorSettings(Settings) then
  begin
    if not DeleteFile(Settings) then Log('KASA Mirror could not remove its settings file.');
  end
  else if FileExists(Settings) then
    Log('KASA Mirror kept a file that could not be confirmed as its settings.');
  if FindFirst(Settings + '.*', Entry) then
  begin
    try
      repeat
        Beside := AddBackslash(Folder) + Entry.Name;
        if IsOrdinaryFile(Beside) and
           ((CompareText(Entry.Name, 'settings.ini.lock') = 0) or
            ((Length(Entry.Name) = Length('settings.ini.') + 6) and IsMirrorSettings(Beside))) then
          DeleteFile(Beside);
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
end;

function StartsWith(const Text, Start: String): Boolean;
begin
  Result := CompareText(Copy(Text, 1, Length(Start)), Start) = 0;
end;

function EndsWith(const Text, Ending: String): Boolean;
begin
  Result := (Length(Text) >= Length(Ending)) and (CompareText(Copy(Text, Length(Text) - Length(Ending) + 1, Length(Ending)), Ending) = 0);
end;

function OnlyDigitsAfter(const Text, Start: String): Boolean;
var
  I: Integer;
begin
  Result := StartsWith(Text, Start) and (Length(Text) > Length(Start));
  if Result then
    for I := Length(Start) + 1 to Length(Text) do
      if Pos(Copy(Text, I, 1), '0123456789') = 0 then Result := False;
end;

function IsHexName(const Text: String): Boolean;
var
  I: Integer;
begin
  Result := Length(Text) >= 40;
  if Result then
    for I := 1 to 40 do
      if Pos(Lowercase(Copy(Text, I, 1)), '0123456789abcdef') = 0 then Result := False;
end;

// The names the app's own pictures (Kind 1), Qt's shader cache (2), Qt's pipeline cache (3) the short-lived pictures an agent looked at (4) and the agent help folder (5) use.
function IsCacheName(const Name: String; const Kind: Integer): Boolean;
begin
  case Kind of
    1: Result := (Pos('-r', Name) > 0) and (Pos('-qt', Name) > 0) and (EndsWith(Name, '.png') or EndsWith(Name, '.partial'));
    2: Result := IsHexName(Name);
    3: Result := StartsWith(Name, 'qqpc_');
    5: Result := (CompareText(Name, 'KASA-MIRROR.md') = 0) or (CompareText(Name, 'agent-links.json') = 0);
    4: Result := (StartsWith(Name, 'phone_') or (StartsWith(Name, 'w') and (Pos(Copy(Name, 2, 1), '0123456789') > 0))) and (EndsWith(Name, '.jpg') or EndsWith(Name, '.png'));
  else
    Result := False;
  end;
end;

procedure RemoveCacheFolder(const Folder: String; const Kind: Integer);
var
  Entry: TFindRec;
begin
  if not IsOrdinaryDirectory(Folder) then Exit;
  if FindFirst(AddBackslash(Folder) + '*', Entry) then
  begin
    try
      repeat
        if ((Entry.Attributes and $410) = 0) and IsCacheName(Entry.Name, Kind) then
          DeleteFile(AddBackslash(Folder) + Entry.Name);
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
  RemoveDir(Folder);  // only if empty
end;

procedure RemoveCaches(const Folder: String);
var
  Entry: TFindRec;
  Kind: Integer;
begin
  if not IsOrdinaryDirectory(Folder) then Exit;
  if FindFirst(AddBackslash(Folder) + '*', Entry) then
  begin
    try
      repeat
        Kind := 0;
        if CompareText(Entry.Name, 'textures') = 0 then Kind := 1
        else if StartsWith(Entry.Name, 'qtshadercache') then Kind := 2
        else if StartsWith(Entry.Name, 'qtpipelinecache') then Kind := 3;
        if Kind > 0 then RemoveCacheFolder(AddBackslash(Folder) + Entry.Name, Kind);
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
  RemoveDir(Folder);  // only if empty
end;

// An unpack folder the app made itself while installing adb (left only when it was stopped in the middle). Links inside it are left alone.
procedure RemoveUnpackFolder(const Folder: String);
var
  Entry: TFindRec;
begin
  if not IsOrdinaryDirectory(Folder) then Exit;
  if FindFirst(AddBackslash(Folder) + '*', Entry) then
  begin
    try
      repeat
        if (Entry.Name <> '.') and (Entry.Name <> '..') then
        begin
          if (Entry.Attributes and $410) = $10 then
            RemoveUnpackFolder(AddBackslash(Folder) + Entry.Name)
          else if (Entry.Attributes and $410) = 0 then
            DeleteFile(AddBackslash(Folder) + Entry.Name);
        end;
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
  RemoveDir(Folder);  // only if empty
end;

// A download folder of the app: only the archive it downloads is deleted from it.
procedure RemoveDownloadFolder(const Folder: String);
var
  Archive: String;
begin
  if not IsOrdinaryDirectory(Folder) then Exit;
  Archive := AddBackslash(Folder) + 'platform-tools.zip';
  if IsOrdinaryFile(Archive) then DeleteFile(Archive);
  RemoveDir(Folder);  // only if empty
end;

// Download folders versions before this one made in the Windows temporary folder (kasa-adb-<random>).
procedure RemoveTempDownloads(const TempFolder: String);
var
  Entry: TFindRec;
begin
  if (TempFolder = '') or not DirExists(TempFolder) then Exit;
  if FindFirst(AddBackslash(TempFolder) + 'kasa-adb-*', Entry) then
  begin
    try
      repeat
        RemoveDownloadFolder(AddBackslash(TempFolder) + Entry.Name);
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
end;

// What an adb installation stopped in the middle leaves in the data folder.
procedure RemoveAdbLeftovers(const Folder: String);
var
  Entry: TFindRec;
begin
  if FindFirst(AddBackslash(Folder) + '*', Entry) then
  begin
    try
      repeat
        if OnlyDigitsAfter(Entry.Name, '.platform-tools.new-') then
          RemoveUnpackFolder(AddBackslash(Folder) + Entry.Name)
        else if OnlyDigitsAfter(Entry.Name, 'platform-tools.old-') then
          RemoveManagedAdb(AddBackslash(Folder) + Entry.Name)
        else if StartsWith(Entry.Name, '.adb-download-') then
          RemoveDownloadFolder(AddBackslash(Folder) + Entry.Name);
      until not FindNext(Entry);
    finally
      FindClose(Entry);
    end;
  end;
end;

procedure RemoveAppUserData(const Folder: String);
begin
  // A junction or symbolic link is never followed. Unknown files stay in place.
  if not IsOrdinaryDirectory(Folder) then Exit;
  RemoveSettings(Folder);
  RemoveCaches(AddBackslash(Folder) + 'cache');
  RemoveCacheFolder(AddBackslash(Folder) + 'agent-pictures', 4);
  RemoveCacheFolder(AddBackslash(Folder) + 'agent-help', 5);
  RemoveManagedAdb(AddBackslash(Folder) + 'platform-tools');
  RemoveAdbLeftovers(Folder);
  if not RemoveDir(Folder) then  // only if empty
    Log('KASA Mirror left its data folder: it holds files the app does not recognise as its own, or one in use.');
end;
