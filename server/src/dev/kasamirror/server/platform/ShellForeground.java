// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.res.Resources;
import android.content.res.TypedArray;

import java.io.InputStream;

/**
 * Some Android versions (Android 11 among them) refuse to open a sound capture for a user that has nothing on the screen: the audio
 * service says "recording not allowed". The shell package ships a small activity of its own; while it is shown the shell counts as
 * being in front and the capture opens. This class shows one of the shell package's own activities for the short moment the capture
 * needs and closes it again. It is used only after a capture was refused (see AudioAccess), never in the normal case, and it names no
 * brand or model: it asks the package manager what the shell package has.
 */
final class ShellForeground {
    private static boolean shown;

    private ShellForeground() {
    }

    /** Shows one of the shell package's activities. Returns false when there is none to show (the caller then reports the original refusal). */
    static synchronized boolean show(Context context) {
        try {
            PackageManager pm = context.getPackageManager();
            PackageInfo info = pm.getPackageInfo(ShellContext.PACKAGE, PackageManager.GET_ACTIVITIES);
            if (info.activities == null) {
                System.err.println("KM_AUDIO the shell package lists no activity");
                return false;
            }
            for (ActivityInfo activity : info.activities) {
                // The shell runs as the package's own user, so an activity that is not exported can still be started. Only one that has no
                // window of its own to show (a see-through theme) is used: the user must not see anything.
                if (!activity.enabled || !seeThrough(pm, activity)) {
                    continue;
                }
                if (run("am", "start", "--activity-no-animation", "-n", ShellContext.PACKAGE + "/" + activity.name)) {
                    shown = true;
                    Thread.sleep(400);                    // the activity has to come to the front before the capture is opened
                    return true;
                }
            }
        } catch (Throwable t) {
            System.err.println("KM_AUDIO foreground not shown: " + t);
        }
        return false;
    }

    private static boolean seeThrough(PackageManager pm, ActivityInfo activity) {
        try {
            int themeRes = activity.getThemeResource();
            if (themeRes == 0) {
                return false;
            }
            Resources.Theme theme = pm.getResourcesForApplication(ShellContext.PACKAGE).newTheme();
            theme.applyStyle(themeRes, true);
            TypedArray a = theme.obtainStyledAttributes(new int[] {android.R.attr.windowIsTranslucent});
            try {
                return a.getBoolean(0, false);
            } finally {
                a.recycle();
            }
        } catch (Throwable t) {
            return false;
        }
    }

    /** Closes what show() opened (the capture that was opened meanwhile keeps running). */
    static synchronized void hide() {
        if (!shown) {
            return;
        }
        shown = false;
        run("am", "force-stop", ShellContext.PACKAGE);
    }

    private static boolean run(String... command) {
        try {
            Process p = new ProcessBuilder(command).redirectErrorStream(true).start();
            try (InputStream in = p.getInputStream()) {
                byte[] sink = new byte[512];
                while (in.read(sink) >= 0) {
                    // the output is not needed; reading it lets the command finish
                }
            }
            return p.waitFor() == 0;
        } catch (Throwable t) {
            System.err.println("KM_AUDIO " + command[0] + " failed: " + t);
            return false;
        }
    }
}
