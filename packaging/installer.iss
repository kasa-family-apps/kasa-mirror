; SPDX-License-Identifier: GPL-3.0-or-later
; Copyright (C) 2026 KASA Family Apps (Emre Doğan)
; KASA Mirror installer (Inno Setup 6: free, including commercial use). Build with packaging\build_installer.ps1
#define AppName "KASA Mirror"
#ifndef AppVersion
#define AppVersion "1.2.0"
#endif
#ifdef TESTUSER
; The isolated test build never shares a Start menu / desktop / Apps entry name with the real app.
#define ShortcutName "KASA Mirror Test"
#else
#define ShortcutName "KASA Mirror"
#endif
#ifdef TESTUSER
#define AppGuid "{{6E2B6C1A-0000-4C58-9D0B-0000000000A1}"
#else
; The per-user Setup has its own identity. The earlier all-users Setup (Program Files, administrator) used the id below; a copy of it
; on this computer is only DETECTED (see InitializeSetup), never changed or removed by this Setup.
#define AppGuid "{{7C1F5E2B-3A9D-4D6E-8B14-2F6A9C0D5E71}"
#define MachineGuid "{{6E2B6C1A-4C58-4B5B-9D0B-4A5D8F2A7A31}"
#endif

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=KASA Family Apps
DefaultGroupName=KASA Mirror
UninstallDisplayName={#ShortcutName}
UninstallDisplayIcon={app}\KASA Mirror.exe
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; One Setup for people and for agents: it installs for the CURRENT USER only (no administrator approval, no UAC prompt), into
; %LOCALAPPDATA%\Programs\KASA Mirror, with the Start menu / desktop shortcuts and the Apps & features entry of that user.
PrivilegesRequired=lowest
AppId={#AppGuid}
#ifdef TESTUSER
DefaultDirName={localappdata}\KASA Mirror Test
UsePreviousAppDir=no
#else
DefaultDirName={autopf}\KASA Mirror
#endif
OutputDir=..\build\installer
#ifdef TESTUSER
OutputBaseFilename=KASA-Mirror-Setup-TEST
#else
OutputBaseFilename=KASA-Mirror-Setup
#endif
SetupIconFile=..\kasamirror\assets\icon.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=yes
UsePreviousLanguage=yes
LanguageDetectionMethod=uilanguage
CloseApplications=yes
RestartApplications=no
DisableProgramGroupPage=yes
VersionInfoVersion={#AppVersion}
VersionInfoCompany=KASA Family Apps
VersionInfoDescription=KASA Mirror Setup

[Languages]
; english FIRST: it is the language used when Windows' display language is not one of the 15. Setup picks the language from the
; Windows display language on a first install; on an update it offers the language of the previous install (UsePreviousLanguage). The language dialog
; (ShowLanguageDialog) is always shown so the user can change it, and the uninstaller uses the chosen language too.
; The information text is shown on the INFORMATION page (InfoBeforeFile): nobody is asked to accept an agreement that does not exist.
Name: "english"; MessagesFile: "compiler:Default.isl"; InfoBeforeFile: "kullanim\en.txt"
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"; InfoBeforeFile: "KULLANIM.txt"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"; InfoBeforeFile: "kullanim\de.txt"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"; InfoBeforeFile: "kullanim\fr.txt"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"; InfoBeforeFile: "kullanim\es.txt"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"; InfoBeforeFile: "kullanim\it.txt"
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"; InfoBeforeFile: "kullanim\pt-BR.txt"
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"; InfoBeforeFile: "kullanim\pl.txt"
Name: "dutch"; MessagesFile: "compiler:Languages\Dutch.isl"; InfoBeforeFile: "kullanim\nl.txt"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"; InfoBeforeFile: "kullanim\ru.txt"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"; InfoBeforeFile: "kullanim\ar.txt"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"; InfoBeforeFile: "kullanim\ja.txt"
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"; InfoBeforeFile: "kullanim\ko.txt"
Name: "chinesesimplified"; MessagesFile: "languages\ChineseSimplified.isl"; InfoBeforeFile: "kullanim\zh-Hans.txt"
Name: "indonesian"; MessagesFile: "languages\Indonesian.isl"; InfoBeforeFile: "kullanim\id.txt"

[Tasks]
; The desktop shortcut is ON by default (owner decision 2026-11-23; the user can untick it, silent installs get it too); Setup remembers the choice for updates (UsePreviousTasks, the default).
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

; An update must not leave files of the previous version behind (parts left out of the package later would stay on the disk): the library folder is
; owned by the program alone (user data lives in %LOCALAPPDATA%), so it is removed before the new files are copied.
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
; the licence text of NumPy, a package the program no longer contains, was left in this folder by an earlier Setup
Type: files; Name: "{app}\licenses\numpy-LICENSE.txt"
; the icons are KASA Mirror's own drawings: the licence text an earlier Setup installed for another icon set is removed
Type: files; Name: "{app}\licenses\Lucide-LICENSE.txt"
[Files]
Source: "..\build\dist\KASA Mirror\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "KULLANIM.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#ShortcutName}"; Filename: "{app}\KASA Mirror.exe"; AppUserModelID: "KASA.Mirror"
Name: "{autodesktop}\{#ShortcutName}"; Filename: "{app}\KASA Mirror.exe"; AppUserModelID: "KASA.Mirror"; Tasks: desktopicon

[Run]
; The `kasamirror` command (a command file in {app}\bin and that folder on the user's own PATH), also for a scripted install.
Filename: "{app}\KASA Mirror.exe"; Parameters: "--command-add"; Flags: runhidden waituntilterminated
; Shown at the end of Setup and ticked by default; unticked = the app is not started; silent installs never start it.
Filename: "{app}\KASA Mirror.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Before the program's files go: the command and PATH entry added above, and what the program added to agent programs (only that).
Filename: "{app}\KASA Mirror.exe"; Parameters: "--uninstall-cleanup"; Flags: runhidden waituntilterminated; RunOnceId: "KasaMirrorCleanup"

[Messages]
; Corrections of Inno's own language files for THIS installer (the files in the Inno folder are not touched): a language prefix
; overrides one message for that language only. Placeholders (%1, %n, [name], [name/ver]) are kept exactly.
; Turkish: the buttons are called Kur and Önceki; the Start menu shortcut always exists, the desktop shortcut is on by default and can be unticked.
turkish.ReadyLabel2a=Kuruluma başlamak için Kur'a, ayarları gözden geçirmek veya değiştirmek için Önceki'ye tıklayın.
turkish.FinishedLabel=[name] uygulaması kuruldu. Başlat menüsünden açabilirsiniz.
; French: the desktop shortcut is optional, so it is not promised.
french.FinishedLabel=L'installation de [name] est terminée. Vous pouvez lancer l'application depuis le menu Démarrer.
; Arabic: typo (بتثبي) and wording.
arabic.InstallingLabel=يرجى الانتظار بينما يثبّت برنامج الإعداد [name] على جهازك.
arabic.SelectLanguageTitle=اختر لغة التثبيت
arabic.ClickFinish=اضغط على «إنهاء» للخروج من معالج التثبيت.
; Korean: no "이(가)" / "을(를)" after a placeholder; sentences that do not need a particle.
korean.SetupLdrStartupMessage=%1 설치를 시작합니다. 계속하시겠습니까?
korean.SetupAppRunningError=설치 프로그램이 현재 실행 중인 프로그램을 감지했습니다: %1%n%n지금 모든 인스턴스를 닫은 다음 확인을 클릭하여 계속하거나 취소를 클릭하여 종료하세요.
korean.UninstallAppRunningError=제거 프로그램이 현재 실행 중인 프로그램을 감지했습니다: %1%n%n지금 모든 인스턴스를 닫은 다음 확인을 클릭하여 계속하거나 취소를 클릭하여 종료하세요.
korean.SelectDirDesc=[name] 설치 위치를 선택하세요.
korean.SelectDirLabel3=설치 프로그램이 다음 폴더에 [name] 프로그램을 설치합니다.
korean.DirExists=다음 폴더가 이미 있습니다:%n%n%1%n%n그래도 해당 폴더에 설치하시겠습니까?
korean.DirDoesntExist=다음 폴더가 없습니다:%n%n%1%n%n폴더를 만드시겠습니까?
korean.SelectTasksLabel2=[name] 설치 중에 수행할 추가 작업을 선택한 후 다음을 클릭하세요.
korean.ReadyLabel1=컴퓨터에 [name] 프로그램을 설치할 준비가 되었습니다.
korean.InstallingLabel=컴퓨터에 [name] 프로그램을 설치하는 동안 잠시 기다려 주세요.
korean.UninstallStatusLabel=컴퓨터에서 %1 프로그램을 제거하는 동안 잠시 기다려 주세요.
korean.UninstalledAll=컴퓨터에서 %1 프로그램을 제거했습니다.
korean.StatusUninstalling=%1 제거 중...
korean.ShutdownBlockReasonInstallingApp=설치 중: %1
korean.ShutdownBlockReasonUninstallingApp=제거 중: %1
; The welcome page says what KASA Mirror is: free and open source (GPL-3.0-or-later), no accounts, no ads, no tracking. The words are the program's own (settings.about_oss, settings.about_oss_sub in the locale files),
; so Setup and the program say the same thing in the same words; each line is Inno's own welcome text of that language with these two lines added.
english.WelcomeLabel2=This will install [name/ver] on your computer.%n%nFree and open source · GPL-3.0-or-later%nNo accounts · No ads · No tracking%n%nIt is recommended that you close all other applications before continuing.
turkish.WelcomeLabel2=Bilgisayarınıza [name/ver] uygulaması kurulacak.%n%nÜcretsiz ve açık kaynak · GPL-3.0-or-later%nHesap yok · Reklam yok · Takip yok%n%nİlerlemeden önce çalışan diğer tüm uygulamaları kapatmanız önerilir.
german.WelcomeLabel2=Dieser Assistent wird jetzt [name/ver] auf Ihrem Computer installieren.%n%nKostenlos und Open Source · GPL-3.0-or-later%nKeine Konten · Keine Werbung · Kein Tracking%n%nSie sollten alle anderen Anwendungen beenden, bevor Sie mit dem Setup fortfahren.
french.WelcomeLabel2=Cet assistant va vous guider dans l'installation de [name/ver] sur votre ordinateur.%n%nGratuit et open source · GPL-3.0-or-later%nAucun compte · Aucune publicité · Aucun suivi%n%nIl est recommandé de fermer toutes les applications actives avant de continuer.
spanish.WelcomeLabel2=Este programa instalará [name/ver] en su sistema.%n%nGratis y de código abierto · GPL-3.0-or-later%nSin cuentas · Sin anuncios · Sin rastreo%n%nSe recomienda cerrar todas las demás aplicaciones antes de continuar.
italian.WelcomeLabel2=[name/ver] sarà installato sul computer.%n%nGratuito e open source · GPL-3.0-or-later%nNessun account · Nessuna pubblicità · Nessun tracciamento%n%nPrima di procedere chiudi tutte le applicazioni attive.
brazilianportuguese.WelcomeLabel2=Isto instalará o [name/ver] no seu computador.%n%nGratuito e de código aberto · GPL-3.0-or-later%nSem contas · Sem anúncios · Sem rastreamento%n%nÉ recomendado que você feche todos os outros aplicativos antes de continuar.
polish.WelcomeLabel2=Aplikacja [name/ver] zostanie teraz zainstalowana na komputerze.%n%nDarmowy i open source · GPL-3.0-or-later%nBez kont · Bez reklam · Bez śledzenia%n%nZalecane jest zamknięcie wszystkich innych uruchomionych programów przed rozpoczęciem procesu instalacji.
dutch.WelcomeLabel2=Hiermee wordt [name/ver] geïnstalleerd op deze computer.%n%nGratis en open source · GPL-3.0-or-later%nGeen accounts · Geen advertenties · Geen tracking%n%nU wordt aanbevolen alle actieve programma's af te sluiten voordat u verder gaat.
russian.WelcomeLabel2=Программа установит [name/ver] на ваш компьютер.%n%nБесплатно и с открытым исходным кодом · GPL-3.0-or-later%nБез учётных записей · Без рекламы · Без отслеживания%n%nРекомендуется закрыть все прочие приложения перед тем, как продолжить.
arabic.WelcomeLabel2=هذا المعالج سيقوم بتثبيت  [name/ver] على جهازك. %n%nمجاني ومفتوح المصدر · GPL-3.0-or-later%nبدون حسابات · بدون إعلانات · بدون تتبّع%n%nمن المستحسن أن تقوم بإغلاق كافة التطبيقات الأخرى قبل المتابعة.
japanese.WelcomeLabel2=このプログラムはご使用のコンピューターへ [name/ver] をインストールします。%n%n無料のオープンソース · GPL-3.0-or-later%nアカウント不要 · 広告なし · 追跡なし%n%n続行する前に他のアプリケーションをすべて終了してください。
korean.WelcomeLabel2=다음 프로그램을 컴퓨터에 설치합니다: [name/ver]%n%n무료 오픈 소스 · GPL-3.0-or-later%n계정 없음 · 광고 없음 · 추적 없음%n%n계속하기 전에 다른 모든 응용 프로그램을 닫는 것이 좋습니다.
chinesesimplified.WelcomeLabel2=这将在您的计算机上安装 [name/ver]。%n%n免费开源 · GPL-3.0-or-later%n无需账户 · 无广告 · 无跟踪%n%n建议您在继续之前关闭所有其他应用程序。
indonesian.WelcomeLabel2=Ini akan memasang [name/ver] di komputer Anda.%n%nGratis dan sumber terbuka · GPL-3.0-or-later%nTanpa akun · Tanpa iklan · Tanpa pelacakan%n%nDisarankan agar Anda menutup semua aplikasi lain sebelum melanjutkan.

; A second uninstaller started while one is open cannot read unins000.dat (Inno holds it): the second one stops with this message
; instead of the raw file-lock text; the first uninstaller is not affected.
english.UninstallOpenError=KASA Mirror cannot be uninstalled right now: another uninstall window is probably already open ("%1" is in use). Use the open window or close it, then try again
turkish.UninstallOpenError=KASA Mirror şu anda kaldırılamıyor: başka bir kaldırma penceresi zaten açık olabilir ("%1" kullanımda). Açık pencereyi kullanın ya da kapatıp yeniden deneyin
german.UninstallOpenError=KASA Mirror kann gerade nicht deinstalliert werden: Wahrscheinlich ist bereits ein anderes Deinstallationsfenster geöffnet („%1“ ist in Gebrauch). Verwenden Sie das geöffnete Fenster oder schließen Sie es und versuchen Sie es erneut
french.UninstallOpenError=KASA Mirror ne peut pas être désinstallé pour le moment : une autre fenêtre de désinstallation est probablement déjà ouverte (« %1 » est utilisé). Utilisez la fenêtre ouverte ou fermez-la, puis réessayez
spanish.UninstallOpenError=No se puede desinstalar KASA Mirror ahora: probablemente ya hay otra ventana de desinstalación abierta («%1» está en uso). Use la ventana abierta o ciérrela e inténtelo de nuevo
italian.UninstallOpenError=Impossibile disinstallare KASA Mirror in questo momento: probabilmente è già aperta un'altra finestra di disinstallazione («%1» è in uso). Usa la finestra aperta oppure chiudila e riprova
brazilianportuguese.UninstallOpenError=Não é possível desinstalar o KASA Mirror agora: provavelmente já há outra janela de desinstalação aberta ("%1" está em uso). Use a janela aberta ou feche-a e tente novamente
polish.UninstallOpenError=Nie można teraz odinstalować KASA Mirror: prawdopodobnie jest już otwarte inne okno odinstalowywania („%1” jest używany). Użyj otwartego okna albo zamknij je i spróbuj ponownie
dutch.UninstallOpenError=KASA Mirror kan nu niet worden verwijderd: er is waarschijnlijk al een ander verwijderingsvenster geopend ("%1" is in gebruik). Gebruik het geopende venster of sluit het en probeer het opnieuw
russian.UninstallOpenError=Сейчас удалить KASA Mirror нельзя: вероятно, уже открыто другое окно удаления (файл «%1» используется). Используйте открытое окно или закройте его и повторите попытку
arabic.UninstallOpenError=لا يمكن إزالة KASA Mirror الآن: ربما توجد نافذة إزالة أخرى مفتوحة بالفعل (الملف "%1" قيد الاستخدام). استخدم النافذة المفتوحة أو أغلقها ثم حاول مرة أخرى
japanese.UninstallOpenError=現在 KASA Mirror をアンインストールできません。別のアンインストール画面がすでに開いている可能性があります（「%1」は使用中です）。開いている画面を使うか、閉じてからもう一度お試しください
korean.UninstallOpenError=지금은 KASA Mirror를 제거할 수 없습니다. 다른 제거 창이 이미 열려 있을 수 있습니다("%1" 파일이 사용 중입니다). 열려 있는 창을 사용하거나 닫은 후 다시 시도하세요
chinesesimplified.UninstallOpenError=目前无法卸载 KASA Mirror：可能已打开另一个卸载窗口（“%1”正在使用中）。请使用已打开的窗口，或将其关闭后重试
indonesian.UninstallOpenError=KASA Mirror tidak dapat dicopot saat ini: kemungkinan jendela pencopotan lain sudah terbuka ("%1" sedang digunakan). Gunakan jendela yang terbuka atau tutup lalu coba lagi

[CustomMessages]
; Overrides of two built-in texts for Turkish (the shortcut is a shortcut, not an icon).
turkish.CreateDesktopIcon=Masaüstü &kısayolu oluştur

; Shown when the all-users (Program Files) copy of the earlier Setup is found; %1 = its folder.
english.CoexistAsk=KASA Mirror is already installed for all users in:%n%n%1%n%nInstalling this version for your account as well would leave two copies with the same name. Recommended: choose No. To switch, remove the all-users copy in Windows Settings > Apps (Windows will ask for administrator approval for that step) and run this Setup again. Your settings and screenshots are kept.%n%nInstall for your account anyway?
turkish.CoexistAsk=KASA Mirror bu bilgisayarda tüm kullanıcılar için zaten kurulu:%n%n%1%n%nBu sürümü hesabınıza da kurarsanız aynı adlı iki kopya olur. Önerilen: Hayır'ı seçin. Geçmek için Windows Ayarlar > Uygulamalar'dan tüm kullanıcılar kopyasını kaldırın (Windows bu adım için yönetici onayı ister) ve bu Kurulum'u yeniden çalıştırın. Ayarlarınız ve ekran görüntüleriniz korunur.%n%nYine de hesabınıza kurulsun mu?
german.CoexistAsk=KASA Mirror ist bereits für alle Benutzer installiert in:%n%n%1%n%nWenn Sie diese Version zusätzlich für Ihr Konto installieren, gibt es zwei Kopien mit demselben Namen. Empfohlen: Nein wählen. Zum Wechseln entfernen Sie die Kopie für alle Benutzer unter Windows-Einstellungen > Apps (Windows verlangt dafür Administratorrechte) und führen dieses Setup erneut aus. Ihre Einstellungen und Screenshots bleiben erhalten.%n%nTrotzdem für Ihr Konto installieren?
french.CoexistAsk=KASA Mirror est déjà installé pour tous les utilisateurs dans :%n%n%1%n%nInstaller aussi cette version pour votre compte laisserait deux copies portant le même nom. Recommandé : choisissez Non. Pour passer à cette version, supprimez la copie pour tous les utilisateurs dans Paramètres Windows > Applications (Windows demandera l'accord d'un administrateur pour cette étape), puis relancez ce programme d'installation. Vos paramètres et vos captures d'écran sont conservés.%n%nInstaller quand même pour votre compte ?
spanish.CoexistAsk=KASA Mirror ya está instalado para todos los usuarios en:%n%n%1%n%nSi instala también esta versión para su cuenta, habrá dos copias con el mismo nombre. Recomendado: elija No. Para cambiar, quite la copia para todos los usuarios en Configuración de Windows > Aplicaciones (Windows pedirá aprobación de administrador para ese paso) y vuelva a ejecutar este instalador. Se conservan sus ajustes y capturas de pantalla.%n%n¿Instalar de todos modos para su cuenta?
italian.CoexistAsk=KASA Mirror è già installato per tutti gli utenti in:%n%n%1%n%nInstallare questa versione anche per il tuo account lascerebbe due copie con lo stesso nome. Consigliato: scegli No. Per passare a questa versione, rimuovi la copia per tutti gli utenti da Impostazioni di Windows > App (Windows chiederà l'approvazione di un amministratore per quel passaggio) ed esegui di nuovo questo programma di installazione. Impostazioni e schermate vengono conservate.%n%nInstallare comunque per il tuo account?
brazilianportuguese.CoexistAsk=O KASA Mirror já está instalado para todos os usuários em:%n%n%1%n%nInstalar esta versão também para a sua conta deixaria duas cópias com o mesmo nome. Recomendado: escolha Não. Para trocar, remova a cópia para todos os usuários em Configurações do Windows > Aplicativos (o Windows pedirá aprovação de administrador nessa etapa) e execute este instalador novamente. Suas configurações e capturas de tela são mantidas.%n%nInstalar para a sua conta mesmo assim?
polish.CoexistAsk=KASA Mirror jest już zainstalowany dla wszystkich użytkowników w:%n%n%1%n%nZainstalowanie tej wersji także dla Twojego konta spowoduje, że będą dwie kopie o tej samej nazwie. Zalecane: wybierz Nie. Aby przełączyć, usuń kopię dla wszystkich użytkowników w Ustawieniach systemu Windows > Aplikacje (Windows poprosi w tym kroku o zgodę administratora) i uruchom ten instalator ponownie. Ustawienia i zrzuty ekranu zostaną zachowane.%n%nZainstalować mimo to dla Twojego konta?
dutch.CoexistAsk=KASA Mirror is al voor alle gebruikers geïnstalleerd in:%n%n%1%n%nAls u deze versie ook voor uw account installeert, ontstaan er twee kopieën met dezelfde naam. Aanbevolen: kies Nee. Om over te stappen verwijdert u de kopie voor alle gebruikers via Windows-instellingen > Apps (Windows vraagt daarvoor om beheerdersgoedkeuring) en voert u deze Setup opnieuw uit. Uw instellingen en schermafbeeldingen blijven behouden.%n%nToch voor uw account installeren?
russian.CoexistAsk=KASA Mirror уже установлен для всех пользователей в:%n%n%1%n%nЕсли установить эту версию ещё и для вашей учётной записи, будет две копии с одним именем. Рекомендуется: выберите «Нет». Чтобы перейти, удалите копию для всех пользователей в Параметрах Windows > Приложения (на этом шаге Windows запросит подтверждение администратора) и снова запустите эту программу установки. Ваши настройки и снимки экрана сохранятся.%n%nВсё равно установить для вашей учётной записи?
arabic.CoexistAsk=برنامج KASA Mirror مثبّت بالفعل لجميع المستخدمين في:%n%n%1%n%nتثبيت هذا الإصدار لحسابك أيضًا سيترك نسختين بالاسم نفسه. الموصى به: اختر «لا». للتبديل، أزل النسخة الخاصة بجميع المستخدمين من إعدادات Windows > التطبيقات (سيطلب Windows موافقة المسؤول لهذه الخطوة) ثم شغّل برنامج الإعداد هذا مرة أخرى. تبقى إعداداتك ولقطات الشاشة.%n%nهل تريد التثبيت لحسابك على أي حال؟
japanese.CoexistAsk=KASA Mirror はすでにすべてのユーザー向けに次の場所にインストールされています:%n%n%1%n%nこのバージョンをお使いのアカウントにもインストールすると、同じ名前のコピーが 2 つになります。推奨: [いいえ] を選択してください。切り替えるには、Windows の設定 > アプリで全ユーザー向けのコピーを削除し（この手順では Windows が管理者の承認を求めます）、このセットアップをもう一度実行してください。設定とスクリーンショットは保持されます。%n%nそれでもお使いのアカウントにインストールしますか?
korean.CoexistAsk=KASA Mirror가 이미 모든 사용자용으로 다음 위치에 설치되어 있습니다:%n%n%1%n%n이 버전을 내 계정에도 설치하면 이름이 같은 복사본이 두 개가 됩니다. 권장: [아니요]를 선택하세요. 전환하려면 Windows 설정 > 앱에서 모든 사용자용 복사본을 제거하고(이 단계에서 Windows가 관리자 승인을 요청합니다) 이 설치 프로그램을 다시 실행하세요. 설정과 스크린샷은 유지됩니다.%n%n그래도 내 계정에 설치하시겠습니까?
chinesesimplified.CoexistAsk=KASA Mirror 已为所有用户安装在:%n%n%1%n%n如果同时为您的账户安装此版本，将出现两个同名副本。建议: 选择“否”。若要切换，请在 Windows 设置 > 应用中删除面向所有用户的副本（此步骤 Windows 会要求管理员批准），然后重新运行此安装程序。您的设置和截图会保留。%n%n仍要为您的账户安装吗?
indonesian.CoexistAsk=KASA Mirror sudah terpasang untuk semua pengguna di:%n%n%1%n%nMemasang versi ini juga untuk akun Anda akan menyisakan dua salinan dengan nama yang sama. Disarankan: pilih Tidak. Untuk beralih, hapus salinan untuk semua pengguna di Pengaturan Windows > Aplikasi (Windows akan meminta persetujuan administrator untuk langkah itu) lalu jalankan Setup ini lagi. Pengaturan dan tangkapan layar Anda tetap tersimpan.%n%nTetap pasang untuk akun Anda?

; The uninstall window (Pascal code below). Every language has all six; Setup falls back to English for a language that lacks one.
english.UninstallCaption=Uninstall KASA Mirror
english.UninstallAsk=KASA Mirror will be removed from this computer: the program files, shortcuts and registry entries are deleted. Other programs and other adb installations on this computer are not touched.
english.UninstallData=The app's settings and preferences, its cache and temporary files, the adb copy downloaded by KASA Mirror (it is closed if it is still running) and the record of your acceptance of Google's Android SDK licence are deleted too. Your screenshots, recordings and copied files are kept. Other adb tools and phone connection records are not touched.
english.AppRunning=KASA Mirror is running. Close it, then start the removal again.
english.UninstallButton=Uninstall
english.CancelButton=Cancel

turkish.UninstallCaption=KASA Mirror kaldırma
turkish.UninstallAsk=KASA Mirror bu bilgisayardan kaldırılacak: program dosyaları, kısayollar ve kayıtlar silinir. Başka programlara ve bilgisayardaki diğer adb kurulumlarına dokunulmaz.
turkish.UninstallData=Uygulamanın ayarları ve tercihleri, önbelleği ve geçici dosyaları, KASA Mirror'ın indirdiği adb kopyası (hâlâ çalışıyorsa kapatılır) ve Google Android SDK lisansını kabul ettiğinize dair kayıt da silinir. Ekran görüntüleriniz, videolarınız ve kopyaladığınız dosyalar kalır. Diğer adb araçlarına ve telefon bağlantı kayıtlarına dokunulmaz.
turkish.AppRunning=KASA Mirror çalışıyor. Uygulamayı kapatıp kaldırmayı yeniden başlatın.
turkish.UninstallButton=Kaldır
turkish.CancelButton=Vazgeç

german.UninstallCaption=KASA Mirror deinstallieren
german.UninstallAsk=KASA Mirror wird von diesem Computer entfernt: Programmdateien, Verknüpfungen und Registrierungseinträge werden gelöscht. Andere Programme und andere adb-Installationen auf diesem Computer bleiben unberührt.
german.UninstallData=Auch die Einstellungen und Vorlieben der App, ihr Zwischenspeicher und ihre temporären Dateien, die von KASA Mirror heruntergeladene adb-Kopie (sie wird beendet, falls sie noch läuft) und die Aufzeichnung Ihrer Zustimmung zur Android SDK-Lizenz von Google werden gelöscht. Ihre Screenshots, Aufnahmen und kopierten Dateien bleiben erhalten. Andere adb-Werkzeuge und Verbindungsdaten von Telefonen bleiben unberührt.
german.AppRunning=KASA Mirror läuft noch. Schließen Sie die App und starten Sie die Deinstallation erneut.
german.UninstallButton=Deinstallieren
german.CancelButton=Abbrechen

french.UninstallCaption=Désinstallation de KASA Mirror
french.UninstallAsk=KASA Mirror va être supprimé de cet ordinateur : les fichiers du programme, les raccourcis et les entrées du registre sont effacés. Les autres programmes et les autres installations d'adb de cet ordinateur ne sont pas touchés.
french.UninstallData=Les paramètres et préférences de l'application, son cache et ses fichiers temporaires, la copie d'adb téléchargée par KASA Mirror (elle est fermée si elle fonctionne encore) et l'enregistrement de votre acceptation de la licence du SDK Android de Google sont supprimés aussi. Vos captures d'écran, enregistrements et fichiers copiés sont conservés. Les autres outils adb et les données de connexion des téléphones ne sont pas touchés.
french.AppRunning=KASA Mirror est en cours d'exécution. Fermez l'application, puis relancez la désinstallation.
french.UninstallButton=Désinstaller
french.CancelButton=Annuler

spanish.UninstallCaption=Desinstalación de KASA Mirror
spanish.UninstallAsk=KASA Mirror se eliminará de este equipo: se borran los archivos del programa, los accesos directos y las entradas del registro. No se tocan otros programas ni otras instalaciones de adb de este equipo.
spanish.UninstallData=También se eliminan los ajustes y preferencias de la aplicación, su caché y sus archivos temporales, la copia de adb descargada por KASA Mirror (se cierra si sigue en ejecución) y el registro de su aceptación de la licencia del SDK de Android de Google. Sus capturas de pantalla, grabaciones y archivos copiados se conservan. No se tocan otras herramientas adb ni los registros de conexión de los teléfonos.
spanish.AppRunning=KASA Mirror se está ejecutando. Ciérrelo y vuelva a iniciar la desinstalación.
spanish.UninstallButton=Desinstalar
spanish.CancelButton=Cancelar

italian.UninstallCaption=Disinstallazione di KASA Mirror
italian.UninstallAsk=KASA Mirror verrà rimosso da questo computer: i file del programma, i collegamenti e le voci del registro vengono eliminati. Gli altri programmi e le altre installazioni di adb su questo computer non vengono toccati.
italian.UninstallData=Vengono eliminati anche le impostazioni e le preferenze dell'app, la cache e i file temporanei, la copia di adb scaricata da KASA Mirror (viene chiusa se è ancora in esecuzione) e il record della tua accettazione della licenza dell'SDK di Android di Google. Catture dello schermo, registrazioni e file copiati vengono conservati. Gli altri strumenti adb e i dati di connessione dei telefoni non vengono toccati.
italian.AppRunning=KASA Mirror è in esecuzione. Chiudi l'app e avvia di nuovo la disinstallazione.
italian.UninstallButton=Disinstalla
italian.CancelButton=Annulla

brazilianportuguese.UninstallCaption=Desinstalação do KASA Mirror
brazilianportuguese.UninstallAsk=O KASA Mirror será removido deste computador: os arquivos do programa, os atalhos e as entradas do registro são excluídos. Outros programas e outras instalações do adb neste computador não são alterados.
brazilianportuguese.UninstallData=As configurações e preferências do app, o cache e os arquivos temporários, a cópia do adb baixada pelo KASA Mirror (ela é fechada se ainda estiver em execução) e o registro da sua aceitação da licença do SDK do Android do Google também são excluídos. Suas capturas de tela, gravações e arquivos copiados são mantidos. Outras ferramentas adb e os registros de conexão dos telefones não são alterados.
brazilianportuguese.AppRunning=O KASA Mirror está em execução. Feche o app e inicie a desinstalação novamente.
brazilianportuguese.UninstallButton=Desinstalar
brazilianportuguese.CancelButton=Cancelar

polish.UninstallCaption=Odinstalowanie KASA Mirror
polish.UninstallAsk=KASA Mirror zostanie usunięty z tego komputera: pliki programu, skróty i wpisy w rejestrze zostaną skasowane. Inne programy i inne instalacje adb na tym komputerze nie zostaną naruszone.
polish.UninstallData=Usunięte zostaną także ustawienia i preferencje aplikacji, jej pamięć podręczna i pliki tymczasowe, kopia adb pobrana przez KASA Mirror (jeśli nadal działa, zostanie zamknięta) oraz zapis zaakceptowania licencji Android SDK firmy Google. Zrzuty ekranu, nagrania i skopiowane pliki zostają. Inne narzędzia adb i zapisy połączeń z telefonami nie zostaną naruszone.
polish.AppRunning=KASA Mirror jest uruchomiony. Zamknij aplikację i uruchom odinstalowywanie ponownie.
polish.UninstallButton=Odinstaluj
polish.CancelButton=Anuluj

dutch.UninstallCaption=KASA Mirror verwijderen
dutch.UninstallAsk=KASA Mirror wordt van deze computer verwijderd: de programmabestanden, snelkoppelingen en registervermeldingen worden gewist. Andere programma's en andere adb-installaties op deze computer blijven ongemoeid.
dutch.UninstallData=Ook de instellingen en voorkeuren van de app, de cache en tijdelijke bestanden, de adb-kopie die KASA Mirror heeft gedownload (die wordt afgesloten als hij nog actief is) en de vastlegging van uw acceptatie van de Android SDK-licentie van Google worden verwijderd. Uw schermafbeeldingen, opnamen en gekopieerde bestanden blijven bewaard. Andere adb-hulpmiddelen en verbindingsgegevens van telefoons blijven ongemoeid.
dutch.AppRunning=KASA Mirror is nog actief. Sluit de app en start het verwijderen opnieuw.
dutch.UninstallButton=Verwijderen
dutch.CancelButton=Annuleren

russian.UninstallCaption=Удаление KASA Mirror
russian.UninstallAsk=KASA Mirror будет удалён с этого компьютера: файлы программы, ярлыки и записи реестра будут удалены. Другие программы и другие установки adb на этом компьютере не затрагиваются.
russian.UninstallData=Также будут удалены настройки и предпочтения приложения, его кэш и временные файлы, копия adb, загруженная KASA Mirror (если она ещё работает, она будет закрыта), и запись о принятии лицензии Android SDK от Google. Ваши снимки экрана, записи и скопированные файлы сохраняются. Другие инструменты adb и записи о подключениях телефонов не затрагиваются.
russian.AppRunning=KASA Mirror запущен. Закройте приложение и запустите удаление снова.
russian.UninstallButton=Удалить
russian.CancelButton=Отмена

arabic.UninstallCaption=إزالة KASA Mirror
arabic.UninstallAsk=ستتم إزالة KASA Mirror من هذا الكمبيوتر: تُحذف ملفات البرنامج والاختصارات وإدخالات السجل. لا تتأثر البرامج الأخرى ولا عمليات تثبيت adb الأخرى على هذا الكمبيوتر.
arabic.UninstallData=تُحذف أيضًا إعدادات التطبيق وتفضيلاته وذاكرته المؤقتة وملفاته المؤقتة، ونسخة adb التي نزّلها KASA Mirror (تُغلق إن كانت لا تزال تعمل)، وسجل موافقتك على ترخيص Android SDK من Google. تبقى لقطات الشاشة والتسجيلات والملفات المنسوخة. لا تتأثر أدوات adb الأخرى ولا سجلات اتصال الهواتف.
arabic.AppRunning=KASA Mirror قيد التشغيل. أغلق التطبيق ثم ابدأ إلغاء التثبيت من جديد.
arabic.UninstallButton=إزالة
arabic.CancelButton=إلغاء

japanese.UninstallCaption=KASA Mirror のアンインストール
japanese.UninstallAsk=KASA Mirror をこのコンピューターから削除します。プログラムのファイル、ショートカット、レジストリの項目が削除されます。このコンピューター上の他のプログラムや他の adb のインストールには影響しません。
japanese.UninstallData=アプリの設定と好み、キャッシュと一時ファイル、KASA Mirror がダウンロードした adb のコピー（実行中の場合は終了します）、Google の Android SDK ライセンスへの同意の記録も削除されます。スクリーンショット、録画、コピーしたファイルは残ります。他の adb ツールと端末の接続記録には影響しません。
japanese.AppRunning=KASA Mirror が実行中です。アプリを閉じてから、もう一度アンインストールを開始してください。
japanese.UninstallButton=アンインストール
japanese.CancelButton=キャンセル

korean.UninstallCaption=KASA Mirror 제거
korean.UninstallAsk=이 컴퓨터에서 KASA Mirror가 제거됩니다. 프로그램 파일, 바로 가기, 레지스트리 항목이 삭제됩니다. 이 컴퓨터의 다른 프로그램과 다른 adb 설치는 건드리지 않습니다.
korean.UninstallData=앱의 설정과 환경설정, 캐시와 임시 파일, KASA Mirror가 내려받은 adb 복사본(아직 실행 중이면 종료됩니다), Google Android SDK 라이선스 동의 기록도 삭제됩니다. 스크린샷, 녹화, 복사한 파일은 유지됩니다. 다른 adb 도구와 휴대폰 연결 기록은 건드리지 않습니다.
korean.AppRunning=KASA Mirror가 실행 중입니다. 앱을 닫은 다음 제거를 다시 시작하세요.
korean.UninstallButton=제거
korean.CancelButton=취소

chinesesimplified.UninstallCaption=卸载 KASA Mirror
chinesesimplified.UninstallAsk=KASA Mirror 将从此计算机中删除：程序文件、快捷方式和注册表项会被删除。此计算机上的其他程序和其他 adb 安装不会受到影响。
chinesesimplified.UninstallData=应用的设置和偏好、缓存和临时文件、KASA Mirror 下载的 adb 副本（如果仍在运行，会先将其关闭）以及您对 Google Android SDK 许可的接受记录也会一并删除。您的截图、录屏和复制的文件会保留。其他 adb 工具和手机连接记录不受影响。
chinesesimplified.AppRunning=KASA Mirror 正在运行。请关闭应用，然后重新开始卸载。
chinesesimplified.UninstallButton=卸载
chinesesimplified.CancelButton=取消

indonesian.UninstallCaption=Pencopotan KASA Mirror
indonesian.UninstallAsk=KASA Mirror akan dihapus dari komputer ini: berkas program, pintasan, dan entri registri dihapus. Program lain dan instalasi adb lain di komputer ini tidak disentuh.
indonesian.UninstallData=Pengaturan dan preferensi aplikasi, cache dan berkas sementara, salinan adb yang diunduh KASA Mirror (ditutup jika masih berjalan), dan catatan persetujuan Anda atas lisensi Android SDK dari Google juga dihapus. Tangkapan layar, rekaman, dan berkas yang Anda salin dipertahankan. Alat adb lain dan catatan sambungan ponsel tidak disentuh.
indonesian.AppRunning=KASA Mirror sedang berjalan. Tutup aplikasinya, lalu mulai pencopotan lagi.
indonesian.UninstallButton=Copot
indonesian.CancelButton=Batal

; ADB step of Setup (ADB-KURULUM-ENTEGRASYON-01): the page, the terms, the progress and the note when the download did not work.
english.AdbPageTitle=ADB tool
english.AdbPageDesc=To connect your phone or tablet, you need to install Google's free ADB tool.
english.AdbOptDownload=Download and install Google's ADB tool (recommended)
english.AdbOptSkip=Not now, I'll set it up when needed
english.AdbTerms=The tool is downloaded from Google and is covered by Google's Android SDK License Agreement. By starting the download you accept it. The file's size, integrity and Google signature are checked. KASA Mirror is already installed; if you skip this or there is no internet, you can install ADB later from the connection setup window.
english.AdbReadTerms=Read the license agreement
english.AdbNextDownload=Download and install
english.AdbNextContinue=Continue
english.AdbProgress=Downloading and checking ADB…
english.AdbFailedNote=ADB could not be downloaded now. KASA Mirror is installed; you can set up ADB later from the connection setup window.
turkish.AdbPageTitle=ADB aracı
turkish.AdbPageDesc=Telefonunuzu veya tabletinizi bağlamak için Google'ın ücretsiz ADB aracını kurmanız gerekiyor.
turkish.AdbOptDownload=Google'ın ADB aracını indir ve kur (önerilen)
turkish.AdbOptSkip=Şimdi değil, gerektiğinde kurarım
turkish.AdbTerms=Araç Google'dan indirilir ve Google'ın Android SDK Lisans Sözleşmesi'ne tabidir. İndirmeyi başlattığınızda bu sözleşmeyi kabul etmiş olursunuz. Dosyanın boyutu, bütünlüğü ve Google imzası doğrulanır. KASA Mirror kuruldu; bunu atlarsanız ya da internet yoksa ADB'yi sonra bağlantı hazırlığı penceresinden kurabilirsiniz.
turkish.AdbReadTerms=Lisans sözleşmesini oku
turkish.AdbNextDownload=İndir ve kur
turkish.AdbNextContinue=Devam et
turkish.AdbProgress=ADB indiriliyor ve doğrulanıyor…
turkish.AdbFailedNote=ADB şimdi indirilemedi. KASA Mirror kuruldu; ADB'yi daha sonra bağlantı hazırlığı penceresinden kurabilirsiniz.
german.AdbPageTitle=ADB-Tool
german.AdbPageDesc=Um Ihr Telefon oder Tablet zu verbinden, müssen Sie das kostenlose ADB-Tool von Google installieren.
german.AdbOptDownload=Googles ADB-Tool herunterladen und installieren (empfohlen)
german.AdbOptSkip=Jetzt nicht, ich richte es bei Bedarf ein
german.AdbTerms=Das Tool wird von Google heruntergeladen und unterliegt Googles Android SDK-Lizenzvereinbarung. Mit dem Start des Downloads akzeptieren Sie sie. Größe, Integrität und Google-Signatur der Datei werden geprüft. KASA Mirror ist installiert; wenn Sie dies überspringen oder kein Internet vorhanden ist, können Sie ADB später im Fenster zur Verbindungsvorbereitung installieren.
german.AdbReadTerms=Lizenzvereinbarung lesen
german.AdbNextDownload=Herunterladen und installieren
german.AdbNextContinue=Weiter
german.AdbProgress=ADB wird heruntergeladen und geprüft…
german.AdbFailedNote=ADB konnte jetzt nicht heruntergeladen werden. KASA Mirror ist installiert; ADB können Sie später im Fenster zur Verbindungsvorbereitung einrichten.
french.AdbPageTitle=Outil ADB
french.AdbPageDesc=Pour connecter votre téléphone ou votre tablette, vous devez installer l'outil ADB gratuit de Google.
french.AdbOptDownload=Télécharger et installer l'outil ADB de Google (recommandé)
french.AdbOptSkip=Pas maintenant, je l'installerai au besoin
french.AdbTerms=L'outil est téléchargé depuis Google et soumis au contrat de licence du SDK Android de Google. En lançant le téléchargement, vous l'acceptez. La taille, l'intégrité et la signature Google du fichier sont vérifiées. KASA Mirror est installé ; si vous passez cette étape ou s'il n'y a pas d'Internet, vous pourrez installer ADB plus tard depuis la fenêtre de préparation de la connexion.
french.AdbReadTerms=Lire le contrat de licence
french.AdbNextDownload=Télécharger et installer
french.AdbNextContinue=Continuer
french.AdbProgress=Téléchargement et vérification d'ADB…
french.AdbFailedNote=ADB n'a pas pu être téléchargé maintenant. KASA Mirror est installé ; vous pourrez installer ADB plus tard depuis la fenêtre de préparation de la connexion.
spanish.AdbPageTitle=Herramienta ADB
spanish.AdbPageDesc=Para conectar su teléfono o tableta, debe instalar la herramienta ADB gratuita de Google.
spanish.AdbOptDownload=Descargar e instalar la herramienta ADB de Google (recomendado)
spanish.AdbOptSkip=Ahora no, la instalaré cuando haga falta
spanish.AdbTerms=La herramienta se descarga de Google y está sujeta al Acuerdo de licencia del SDK de Android de Google. Al iniciar la descarga, lo acepta. Se comprueban el tamaño, la integridad y la firma de Google del archivo. KASA Mirror está instalado; si omite este paso o no hay Internet, puede instalar ADB más tarde desde la ventana de preparación de la conexión.
spanish.AdbReadTerms=Leer el acuerdo de licencia
spanish.AdbNextDownload=Descargar e instalar
spanish.AdbNextContinue=Continuar
spanish.AdbProgress=Descargando y comprobando ADB…
spanish.AdbFailedNote=No se pudo descargar ADB ahora. KASA Mirror está instalado; puede instalar ADB más tarde desde la ventana de preparación de la conexión.
italian.AdbPageTitle=Strumento ADB
italian.AdbPageDesc=Per collegare il tuo telefono o tablet devi installare lo strumento ADB gratuito di Google.
italian.AdbOptDownload=Scarica e installa lo strumento ADB di Google (consigliato)
italian.AdbOptSkip=Non ora, lo installerò quando serve
italian.AdbTerms=Lo strumento viene scaricato da Google ed è soggetto al Contratto di licenza dell'SDK Android di Google. Avviando il download lo accetti. Vengono verificati dimensione, integrità e firma Google del file. KASA Mirror è installato; se salti questo passaggio o non c'è Internet, potrai installare ADB più tardi dalla finestra di preparazione della connessione.
italian.AdbReadTerms=Leggi il contratto di licenza
italian.AdbNextDownload=Scarica e installa
italian.AdbNextContinue=Continua
italian.AdbProgress=Download e verifica di ADB in corso…
italian.AdbFailedNote=Non è stato possibile scaricare ADB ora. KASA Mirror è installato; potrai installare ADB più tardi dalla finestra di preparazione della connessione.
brazilianportuguese.AdbPageTitle=Ferramenta ADB
brazilianportuguese.AdbPageDesc=Para conectar seu telefone ou tablet, você precisa instalar a ferramenta ADB gratuita do Google.
brazilianportuguese.AdbOptDownload=Baixar e instalar a ferramenta ADB do Google (recomendado)
brazilianportuguese.AdbOptSkip=Agora não, instalarei quando precisar
brazilianportuguese.AdbTerms=A ferramenta é baixada do Google e está sujeita ao Contrato de Licença do SDK do Android do Google. Ao iniciar o download, você o aceita. O tamanho, a integridade e a assinatura do Google do arquivo são verificados. O KASA Mirror já está instalado; se você pular esta etapa ou não houver internet, poderá instalar o ADB depois pela janela de preparação da conexão.
brazilianportuguese.AdbReadTerms=Ler o contrato de licença
brazilianportuguese.AdbNextDownload=Baixar e instalar
brazilianportuguese.AdbNextContinue=Continuar
brazilianportuguese.AdbProgress=Baixando e verificando o ADB…
brazilianportuguese.AdbFailedNote=Não foi possível baixar o ADB agora. O KASA Mirror foi instalado; você pode instalar o ADB depois pela janela de preparação da conexão.
polish.AdbPageTitle=Narzędzie ADB
polish.AdbPageDesc=Aby połączyć telefon lub tablet, musisz zainstalować bezpłatne narzędzie ADB firmy Google.
polish.AdbOptDownload=Pobierz i zainstaluj narzędzie ADB firmy Google (zalecane)
polish.AdbOptSkip=Nie teraz, zainstaluję je w razie potrzeby
polish.AdbTerms=Narzędzie jest pobierane od Google i podlega Umowie licencyjnej Android SDK firmy Google. Rozpoczynając pobieranie, akceptujesz ją. Sprawdzane są rozmiar, integralność i podpis Google pliku. KASA Mirror jest zainstalowany; jeśli pominiesz ten krok lub nie będzie internetu, ADB możesz zainstalować później w oknie przygotowania połączenia.
polish.AdbReadTerms=Przeczytaj umowę licencyjną
polish.AdbNextDownload=Pobierz i zainstaluj
polish.AdbNextContinue=Kontynuuj
polish.AdbProgress=Pobieranie i sprawdzanie ADB…
polish.AdbFailedNote=Nie udało się teraz pobrać ADB. KASA Mirror został zainstalowany; ADB możesz zainstalować później w oknie przygotowania połączenia.
dutch.AdbPageTitle=ADB-tool
dutch.AdbPageDesc=Om je telefoon of tablet te verbinden, moet je de gratis ADB-tool van Google installeren.
dutch.AdbOptDownload=De ADB-tool van Google downloaden en installeren (aanbevolen)
dutch.AdbOptSkip=Nu niet, ik stel het in wanneer nodig
dutch.AdbTerms=De tool wordt van Google gedownload en valt onder de Android SDK-licentieovereenkomst van Google. Door de download te starten ga je akkoord. De grootte, integriteit en Google-handtekening van het bestand worden gecontroleerd. KASA Mirror is geïnstalleerd; als je dit overslaat of er geen internet is, kun je ADB later installeren via het venster voor het voorbereiden van de verbinding.
dutch.AdbReadTerms=De licentieovereenkomst lezen
dutch.AdbNextDownload=Downloaden en installeren
dutch.AdbNextContinue=Doorgaan
dutch.AdbProgress=ADB downloaden en controleren…
dutch.AdbFailedNote=ADB kon nu niet worden gedownload. KASA Mirror is geïnstalleerd; je kunt ADB later instellen via het venster voor het voorbereiden van de verbinding.
russian.AdbPageTitle=Инструмент ADB
russian.AdbPageDesc=Чтобы подключить телефон или планшет, нужно установить бесплатный инструмент ADB от Google.
russian.AdbOptDownload=Скачать и установить инструмент ADB от Google (рекомендуется)
russian.AdbOptSkip=Не сейчас, установлю при необходимости
russian.AdbTerms=Инструмент загружается с серверов Google и подпадает под Лицензионное соглашение Android SDK от Google. Начав загрузку, вы принимаете его. Проверяются размер, целостность и подпись Google для файла. KASA Mirror уже установлен; если вы пропустите этот шаг или интернета нет, ADB можно установить позже в окне подготовки подключения.
russian.AdbReadTerms=Прочитать лицензионное соглашение
russian.AdbNextDownload=Скачать и установить
russian.AdbNextContinue=Продолжить
russian.AdbProgress=Загрузка и проверка ADB…
russian.AdbFailedNote=Сейчас не удалось загрузить ADB. KASA Mirror установлен; ADB можно установить позже в окне подготовки подключения.
arabic.AdbPageTitle=أداة ADB
arabic.AdbPageDesc=لتوصيل هاتفك أو جهازك اللوحي، عليك تثبيت أداة ADB المجانية من Google.
arabic.AdbOptDownload=تنزيل أداة ADB من Google وتثبيتها (موصى به)
arabic.AdbOptSkip=ليس الآن، سأثبّتها عند الحاجة
arabic.AdbTerms=يتم تنزيل الأداة من Google وتخضع لاتفاقية ترخيص Android SDK من Google. ببدء التنزيل فإنك توافق عليها. يتم التحقق من حجم الملف وسلامته وتوقيع Google. تم تثبيت KASA Mirror بالفعل؛ وإذا تخطيت هذه الخطوة أو لم يتوفر إنترنت، يمكنك تثبيت ADB لاحقًا من نافذة تجهيز الاتصال.
arabic.AdbReadTerms=قراءة اتفاقية الترخيص
arabic.AdbNextDownload=تنزيل وتثبيت
arabic.AdbNextContinue=متابعة
arabic.AdbProgress=جارٍ تنزيل ADB والتحقق منه…
arabic.AdbFailedNote=تعذر تنزيل ADB الآن. تم تثبيت KASA Mirror، ويمكنك تثبيت ADB لاحقًا من نافذة تجهيز الاتصال.
japanese.AdbPageTitle=ADB ツール
japanese.AdbPageDesc=スマートフォンまたはタブレットを接続するには、Google の無料の ADB ツールをインストールする必要があります。
japanese.AdbOptDownload=Google の ADB ツールをダウンロードしてインストールする(推奨)
japanese.AdbOptSkip=今はしない(必要になったときに設定する)
japanese.AdbTerms=このツールは Google からダウンロードされ、Google の Android SDK ライセンス契約が適用されます。ダウンロードを開始すると、この契約に同意したものとみなされます。ファイルのサイズ、完全性、Google の署名が確認されます。KASA Mirror はインストール済みです。この手順をスキップした場合やインターネットに接続できない場合は、後で接続準備ウィンドウから ADB をインストールできます。
japanese.AdbReadTerms=ライセンス契約を読む
japanese.AdbNextDownload=ダウンロードしてインストール
japanese.AdbNextContinue=続行
japanese.AdbProgress=ADB をダウンロードして確認しています…
japanese.AdbFailedNote=今は ADB をダウンロードできませんでした。KASA Mirror はインストールされました。ADB は後で接続準備ウィンドウからインストールできます。
korean.AdbPageTitle=ADB 도구
korean.AdbPageDesc=휴대폰이나 태블릿을 연결하려면 Google의 무료 ADB 도구를 설치해야 합니다.
korean.AdbOptDownload=Google의 ADB 도구를 다운로드하고 설치(권장)
korean.AdbOptSkip=지금은 안 함, 필요할 때 설치
korean.AdbTerms=이 도구는 Google에서 다운로드되며 Google의 Android SDK 라이선스 계약이 적용됩니다. 다운로드를 시작하면 이 계약에 동의하는 것으로 간주됩니다. 파일의 크기, 무결성, Google 서명이 확인됩니다. KASA Mirror는 이미 설치되었습니다. 이 단계를 건너뛰거나 인터넷이 없으면 나중에 연결 준비 창에서 ADB를 설치할 수 있습니다.
korean.AdbReadTerms=라이선스 계약 읽기
korean.AdbNextDownload=다운로드 및 설치
korean.AdbNextContinue=계속
korean.AdbProgress=ADB를 다운로드하고 확인하는 중…
korean.AdbFailedNote=지금은 ADB를 다운로드하지 못했습니다. KASA Mirror는 설치되었으며, ADB는 나중에 연결 준비 창에서 설치할 수 있습니다.
chinesesimplified.AdbPageTitle=ADB 工具
chinesesimplified.AdbPageDesc=要连接手机或平板,需要安装 Google 提供的免费 ADB 工具。
chinesesimplified.AdbOptDownload=下载并安装 Google 的 ADB 工具(推荐)
chinesesimplified.AdbOptSkip=暂不安装,需要时再设置
chinesesimplified.AdbTerms=该工具从 Google 下载,受 Google 的 Android SDK 许可协议约束。开始下载即表示您接受该协议。将校验文件的大小、完整性和 Google 签名。KASA Mirror 已安装;如果您跳过此步骤或没有网络,可以稍后在连接准备窗口中安装 ADB。
chinesesimplified.AdbReadTerms=阅读许可协议
chinesesimplified.AdbNextDownload=下载并安装
chinesesimplified.AdbNextContinue=继续
chinesesimplified.AdbProgress=正在下载并校验 ADB…
chinesesimplified.AdbFailedNote=现在无法下载 ADB。KASA Mirror 已安装,您可以稍后在连接准备窗口中安装 ADB。
indonesian.AdbPageTitle=Alat ADB
indonesian.AdbPageDesc=Untuk menghubungkan ponsel atau tablet Anda, Anda perlu memasang alat ADB gratis dari Google.
indonesian.AdbOptDownload=Unduh dan pasang alat ADB dari Google (disarankan)
indonesian.AdbOptSkip=Nanti saja, saya akan memasangnya saat diperlukan
indonesian.AdbTerms=Alat ini diunduh dari Google dan tunduk pada Perjanjian Lisensi Android SDK dari Google. Dengan memulai unduhan, Anda menyetujuinya. Ukuran, integritas, dan tanda tangan Google pada berkas diperiksa. KASA Mirror sudah terpasang; jika Anda melewati langkah ini atau tidak ada internet, Anda dapat memasang ADB nanti dari jendela persiapan koneksi.
indonesian.AdbReadTerms=Baca perjanjian lisensi
indonesian.AdbNextDownload=Unduh dan pasang
indonesian.AdbNextContinue=Lanjutkan
indonesian.AdbProgress=Mengunduh dan memeriksa ADB…
indonesian.AdbFailedNote=ADB tidak dapat diunduh sekarang. KASA Mirror sudah terpasang; Anda dapat memasang ADB nanti dari jendela persiapan koneksi.

[Code]
#include "uninstall_data.iss"
// One window for uninstalling: the question, what is deleted and what stays, the progress. The real removal runs
// as a silent second run of this uninstaller, so Windows shows no further confirmation or "finished" boxes.
// Every removal (this window or a scripted one) also deletes the app's own data (see uninstall_data.iss). User-created files stay in place.
var
  AskLabel, DataNote: TNewStaticText;
  RemoveButton, CancelButton: TNewButton;
  Form: TSetupForm;

function UserDataDir(): String;
begin
  Result := ExpandConstant('{localappdata}\KASA Mirror');
end;

function HasParam(const Name: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), Name) = 0 then Result := True;
end;

// ---- ADB step (ADB-KURULUM-ENTEGRASYON-01) ----------------------------------------------------------------------------------------
// The program talks to phones through Google's adb. Whether an adb is already usable is decided by the program itself (kasamirror/host/adb.py is_usable: compatible protocol and a
// valid Google LLC signature, checked by Windows before it is run), not by a second copy of that rule in Setup: after the files are copied Setup asks the installed program
// (`KASA Mirror.exe --adb-setup --check`). Only when it answers "none usable" (no adb, a damaged one, one that is too old or not Google's) the page after the installation offers
// the download: ticked by default, skippable, the terms in one sentence. The button that starts the download reads "Download and install"; when the page only goes on it reads
// "Continue". The download is the program's own step (`--adb-setup --accept`, the same checks as everywhere else). Scripted installs download nothing unless /ACCEPTADB is given.
// A skipped or failed step never stops Setup: the program offers the same download later. Nothing of any other adb, its running server or its keys is touched.
const
  AdbTermsUrl = 'https://developer.android.com/studio/terms';
var
  AdbPage: TInputOptionWizardPage;
  AdbTermsLabel, AdbLinkLabel: TNewStaticText;
  AdbBar: TNewProgressBar;
  AdbAccepted, AdbInstalled, AdbChecked, AdbUsable, AdbButtonChanged, AdbButtonSaved, AdbRan: Boolean;
  AdbNextLeft, AdbNextWidth, AdbBackLeft: Integer;

// 0 = the program found a usable adb (or could not be asked: then nothing is offered, the program offers it itself later)
function AdbUsableAlready(): Boolean;
var
  Code: Integer;
begin
  if not AdbChecked then
  begin
    AdbChecked := True;
    AdbUsable := True;
    if Exec(ExpandConstant('{app}\KASA Mirror.exe'), '--adb-setup --check', '', SW_HIDE, ewWaitUntilTerminated, Code) then
    begin
      AdbUsable := (Code <> 4);
      Log('ADB check: exit code ' + IntToStr(Code));
    end
    else
      Log('ADB check: the program could not be started');
  end;
  Result := AdbUsable;
end;

procedure AdbOpenTerms(Sender: TObject);
var
  Code: Integer;
begin
  ShellExec('open', AdbTermsUrl, '', '', SW_SHOWNORMAL, ewNoWait, Code);
end;

// The caption of the button is longer than "Next": the button grows to the left (its right edge stays) so the words are never cut; the Back button moves with it.
// (Right-to-left Setup languages keep the standard width: there the coordinates are mirrored.)
procedure AdbWidenNext(const Text: String);
var
  W: Integer;
  Probe: TBitmap;
begin
  if not AdbButtonSaved then
  begin
    AdbNextLeft := WizardForm.NextButton.Left;
    AdbNextWidth := WizardForm.NextButton.Width;
    AdbBackLeft := WizardForm.BackButton.Left;
    AdbButtonSaved := True;
  end;
  if ActiveLanguage() = 'arabic' then Exit;
  Probe := TBitmap.Create;
  try
    Probe.Canvas.Font.Name := WizardForm.NextButton.Font.Name;
    Probe.Canvas.Font.Size := WizardForm.NextButton.Font.Size;
    W := Probe.Canvas.TextWidth(Text) + ScaleX(32);
  finally
    Probe.Free;
  end;
  if W < AdbNextWidth then W := AdbNextWidth;
  WizardForm.NextButton.Width := W;
  WizardForm.NextButton.Left := AdbNextLeft + AdbNextWidth - W;
  WizardForm.BackButton.Left := AdbBackLeft - (W - AdbNextWidth);
end;

procedure AdbRestoreButtons();
begin
  if not AdbButtonSaved then Exit;
  WizardForm.NextButton.Width := AdbNextWidth;
  WizardForm.NextButton.Left := AdbNextLeft;
  WizardForm.BackButton.Left := AdbBackLeft;
end;

procedure AdbUpdateButton();
begin
  if AdbPage.SelectedValueIndex = 0 then
  begin
    WizardForm.NextButton.Caption := CustomMessage('AdbNextDownload');
    AdbWidenNext(CustomMessage('AdbNextDownload'));
  end
  else
  begin
    WizardForm.NextButton.Caption := CustomMessage('AdbNextContinue');
    AdbWidenNext(CustomMessage('AdbNextContinue'));
  end;
  AdbButtonChanged := True;
end;

procedure AdbChoiceChanged(Sender: TObject);
begin
  if WizardForm.CurPageID = AdbPage.ID then AdbUpdateButton();
end;

procedure InitializeWizard();
begin
  AdbAccepted := HasParam('/ACCEPTADB');
  // after the installation: the program is installed by then and can be asked
  AdbPage := CreateInputOptionPage(wpInstalling, CustomMessage('AdbPageTitle'), CustomMessage('AdbPageDesc'), '', True, False);
  AdbPage.Add(CustomMessage('AdbOptDownload'));
  AdbPage.Add(CustomMessage('AdbOptSkip'));
  AdbPage.SelectedValueIndex := 0;                                     // the recommended choice is ticked by default
  AdbPage.CheckListBox.Height := ScaleY(52);
  AdbPage.CheckListBox.OnClickCheck := @AdbChoiceChanged;
  AdbTermsLabel := TNewStaticText.Create(AdbPage);
  AdbTermsLabel.Parent := AdbPage.Surface;
  AdbTermsLabel.WordWrap := True;
  AdbTermsLabel.AutoSize := True;
  AdbTermsLabel.Left := 0;
  AdbTermsLabel.Width := AdbPage.SurfaceWidth;
  AdbTermsLabel.Top := AdbPage.CheckListBox.Top + AdbPage.CheckListBox.Height + ScaleY(14);
  AdbTermsLabel.Caption := CustomMessage('AdbTerms');
  AdbLinkLabel := TNewStaticText.Create(AdbPage);
  AdbLinkLabel.Parent := AdbPage.Surface;
  AdbLinkLabel.AutoSize := True;
  AdbLinkLabel.Left := 0;
  AdbLinkLabel.Top := AdbTermsLabel.Top + AdbTermsLabel.Height + ScaleY(10);
  AdbLinkLabel.Caption := CustomMessage('AdbReadTerms');
  AdbLinkLabel.Font.Style := [fsUnderline];
  AdbLinkLabel.Font.Color := clHotLight;
  AdbLinkLabel.Cursor := crHand;
  AdbLinkLabel.OnClick := @AdbOpenTerms;
  AdbBar := TNewProgressBar.Create(AdbPage);
  AdbBar.Parent := AdbPage.Surface;
  AdbBar.Left := 0;
  AdbBar.Width := AdbPage.SurfaceWidth;
  AdbBar.Top := AdbLinkLabel.Top + AdbLinkLabel.Height + ScaleY(16);
  AdbBar.Height := ScaleY(18);
  AdbBar.Visible := False;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  // a scripted install never shows the page (and never takes the download for the user): only /ACCEPTADB does
  if PageID = AdbPage.ID then
    Result := WizardSilent or (not AdbInstalled) or AdbUsableAlready();
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = AdbPage.ID then
    AdbUpdateButton()
  else if AdbButtonChanged then
  begin
    AdbRestoreButtons();
    if CurPageID = wpReady then
      WizardForm.NextButton.Caption := SetupMessage(msgButtonInstall)
    else if CurPageID = wpFinished then
    begin
      WizardForm.NextButton.Caption := SetupMessage(msgButtonFinish);
      WizardForm.BackButton.Visible := False;           // nothing to go back to after the installation
    end
    else
      WizardForm.NextButton.Caption := SetupMessage(msgButtonNext);
    AdbButtonChanged := False;
  end;
end;

// The program's own download step (see above). `OnPage` = the wizard page shows the progress; a failure is told once (not in scripted installs).
procedure RunAdbStep(OnPage: Boolean);
var
  Code: Integer;
  ResultFile, Outcome: String;
  Text: AnsiString;
begin
  if (not AdbAccepted) or AdbRan then Exit;
  AdbRan := True;
  ResultFile := ExpandConstant('{tmp}\kasa-adb-result.txt');
  if OnPage then
  begin
    WizardForm.PageDescriptionLabel.Caption := CustomMessage('AdbProgress');
    AdbBar.Style := npbstMarquee;
    AdbBar.Visible := True;
    WizardForm.NextButton.Enabled := False;
    WizardForm.BackButton.Enabled := False;
    WizardForm.CancelButton.Enabled := False;
  end;
  try
    if Exec(ExpandConstant('{app}\KASA Mirror.exe'), '--adb-setup --accept --result "' + ResultFile + '"', '', SW_HIDE, ewWaitUntilTerminated, Code) then
    begin
      Outcome := '';
      if LoadStringFromFile(ResultFile, Text) then Outcome := Trim(String(Text));
      Log('ADB step: exit code ' + IntToStr(Code) + ', ' + Outcome);
    end
    else
    begin
      Code := 3;
      Log('ADB step: the program could not be started');
    end;
  finally
    if OnPage then
    begin
      AdbBar.Visible := False;
      WizardForm.NextButton.Enabled := True;
      WizardForm.CancelButton.Enabled := True;
    end;
  end;
  if (Code = 3) and not WizardSilent then
    MsgBox(CustomMessage('AdbFailedNote'), mbInformation, MB_OK);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = AdbPage.ID) and not WizardSilent then
  begin
    AdbAccepted := (AdbPage.SelectedValueIndex = 0);
    RunAdbStep(True);
  end;
end;

#ifndef TESTUSER
// The earlier Setup installed for ALL users (Program Files, administrator). This per-user Setup never touches that copy. Two copies
// with the same name are only installed on an explicit choice: a wizard answer, or /COEXIST for scripted installs. A scripted
// install without /COEXIST stops before changing anything (exit code 1, see the log with /LOG).
function MachineWideCopy(var Where: String): Boolean;
var
  Loc: String;
begin
  Result := False;
  Where := '';
  if RegQueryStringValue(HKLM64, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#Copy(MachineGuid,2)}_is1', 'InstallLocation', Loc) then
  begin
    Result := True;
    Where := RemoveBackslash(Loc);
  end
  else if FileExists(ExpandConstant('{commonpf64}\KASA Mirror\KASA Mirror.exe')) then
  begin
    Result := True;
    Where := ExpandConstant('{commonpf64}\KASA Mirror');
  end;
end;

function InitializeSetup(): Boolean;
var
  Where: String;
begin
  Result := True;
  if HasParam('/COEXIST') then Exit;
  if MachineWideCopy(Where) then
  begin
    Log('KASA Mirror is already installed for all users in ' + Where + '. This per-user Setup stopped without changing anything. Remove that copy in Windows Settings > Apps first, or run this Setup with /COEXIST to keep both.');
    if HasParam('/SILENT') or HasParam('/VERYSILENT') then
      Result := False
    else
      Result := (MsgBox(FmtMessage(CustomMessage('CoexistAsk'), [Where]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES);
  end;
end;
#endif

// Uninstalling from Windows Settings > Apps starts "unins000.exe /SILENT /KASAUI" (see [Registry]): Windows' own
// confirmation and "finished" boxes are then skipped and this one window carries the question and says what is deleted.
function InitializeUninstall(): Boolean;
var
  Y, BtnW, FormW: Integer;
begin
  // an open program would keep its files and write its settings again after they are removed
  if OwnProcesses(ExpandConstant('{app}'), 'KASA Mirror.exe', False) > AgentHelpers(ExpandConstant('{app}'), False) then
  begin
    Log('KASA Mirror is running: nothing was removed.');
    if not UninstallSilent() or HasParam('/KASAUI') then MsgBox(CustomMessage('AppRunning'), mbError, MB_OK);
    Result := False;
    Exit;
  end;
  Result := True;
  if UninstallSilent() and not HasParam('/KASAUI') then Exit;      // scripted removal: no questions
  Result := False;
  FormW := ScaleX(460);
  Form := CreateCustomForm(FormW, ScaleY(220), False, True);
  try
    Form.Caption := CustomMessage('UninstallCaption');
    // Texts come from the language chosen at install time. Labels wrap (AutoSize + WordWrap) and everything below them is
    // placed from their real height, so a longer translation moves the rest down instead of being cut.
    AskLabel := TNewStaticText.Create(Form);
    AskLabel.Parent := Form;
    AskLabel.WordWrap := True;
    AskLabel.AutoSize := True;
    AskLabel.Left := ScaleX(16);
    AskLabel.Top := ScaleY(16);
    AskLabel.Width := FormW - ScaleX(32);
    AskLabel.Caption := CustomMessage('UninstallAsk');
    Y := AskLabel.Top + AskLabel.Height + ScaleY(12);
    DataNote := TNewStaticText.Create(Form);
    DataNote.Parent := Form;
    DataNote.WordWrap := True;
    DataNote.AutoSize := True;
    DataNote.Left := ScaleX(16);
    DataNote.Top := Y;
    DataNote.Width := FormW - ScaleX(32);
    DataNote.Caption := CustomMessage('UninstallData');
    Y := DataNote.Top + DataNote.Height + ScaleY(16);
    BtnW := ScaleX(110);
    CancelButton := TNewButton.Create(Form);
    CancelButton.Parent := Form;
    CancelButton.SetBounds(FormW - ScaleX(16) - BtnW, Y, BtnW, ScaleY(28));
    CancelButton.Caption := CustomMessage('CancelButton');
    CancelButton.ModalResult := mrCancel;
    CancelButton.Cancel := True;
    RemoveButton := TNewButton.Create(Form);
    RemoveButton.Parent := Form;
    RemoveButton.SetBounds(CancelButton.Left - ScaleX(8) - BtnW, Y, BtnW, ScaleY(28));
    RemoveButton.Caption := CustomMessage('UninstallButton');
    RemoveButton.Default := True;
    RemoveButton.ModalResult := mrOk;
    // The window is exactly as wide as its content plus the same margin on both sides (no empty strip on the right).
    Form.ClientWidth := FormW;
    Form.ClientHeight := Y + ScaleY(28) + ScaleY(16);
    Result := (Form.ShowModal() = mrOk);
  finally
    Form.Free();
  end;
end;

// An update or reinstall: the windowless agent helpers hold the program's file and are closed first.
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if AgentHelpers(ExpandConstant('{app}'), True) > 0 then Sleep(800);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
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
end;

// The language chosen in Setup is the program's language at its first start: it is noted in the program's own settings file ([language] setup=<code>),
// the same file the program reads (a language the user chose inside the program, or noted by an earlier install, is never replaced: an update keeps it).
function AppLanguageCode(): String;
var
  L: String;
begin
  L := ActiveLanguage();
  Result := 'en';
  if L = 'turkish' then Result := 'tr'
  else if L = 'german' then Result := 'de'
  else if L = 'french' then Result := 'fr'
  else if L = 'spanish' then Result := 'es'
  else if L = 'italian' then Result := 'it'
  else if L = 'brazilianportuguese' then Result := 'pt-BR'
  else if L = 'polish' then Result := 'pl'
  else if L = 'dutch' then Result := 'nl'
  else if L = 'russian' then Result := 'ru'
  else if L = 'arabic' then Result := 'ar'
  else if L = 'japanese' then Result := 'ja'
  else if L = 'korean' then Result := 'ko'
  else if L = 'chinesesimplified' then Result := 'zh-Hans'
  else if L = 'indonesian' then Result := 'id';
end;

procedure NoteSetupLanguage();
var
  Ini: String;
begin
  ForceDirectories(UserDataDir());
  Ini := UserDataDir() + '\settings.ini';
  if LowerCase(GetIniString('language', 'explicit', '', Ini)) = 'true' then Exit;      // the user's own choice stays
  if GetIniString('language', 'setup', '', Ini) <> '' then Exit;                       // an update keeps what the first install noted
  SetIniString('language', 'setup', AppLanguageCode(), Ini);
end;

// Windows Settings > Apps runs the UninstallString: point it at the one-window flow (written after Setup's own entry).
procedure CurStepChanged(CurStep: TSetupStep);
var
  Root: Integer;
begin
  if CurStep = ssPostInstall then NoteSetupLanguage();
  if CurStep = ssPostInstall then AdbInstalled := True;
  if (CurStep = ssPostInstall) and WizardSilent then RunAdbStep(False);
  if CurStep = ssDone then
  begin
    if IsAdminInstallMode then Root := HKLM else Root := HKCU;
    RegWriteStringValue(Root, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#Copy(AppGuid,2)}_is1', 'UninstallString',
                        '"' + ExpandConstant('{uninstallexe}') + '" /SILENT /KASAUI');
  end;
end;
