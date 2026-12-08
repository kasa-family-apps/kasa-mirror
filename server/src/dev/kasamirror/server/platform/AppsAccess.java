// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;

import java.util.ArrayList;
import java.util.List;

/** The apps the phone's own launcher offers (name, package, activity), through the public package manager. */
public final class AppsAccess {
    private AppsAccess() {
    }

    public static List<String[]> launchable() throws Exception {
        Context context = SystemContext.shell();
        PackageManager manager = context.getPackageManager();
        Intent intent = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        List<String[]> out = new ArrayList<>();
        for (ResolveInfo info : manager.queryIntentActivities(intent, 0)) {
            String name;
            try {
                name = String.valueOf(info.loadLabel(manager));
            } catch (Throwable t) {
                name = info.activityInfo.packageName;
            }
            out.add(new String[] {name, info.activityInfo.packageName, info.activityInfo.name});
        }
        return out;
    }
}
