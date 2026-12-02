// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Bundle;
import android.os.IBinder;

import java.lang.reflect.Method;

/**
 * One row of the phone's "system" settings, read and written inside this process: the same calls the phone's own `content` and
 * `settings` commands make (hidden Android APIs, through reflection), without starting a program for each. Which rows may be
 * touched is decided by the caller; nothing here is reachable from the PC by itself.
 */
public final class SystemSettings {
    private static final String AUTHORITY = "settings";
    private static Object provider;

    private SystemSettings() {
    }

    /** A row as the phone has it now. A row that does not exist has no value and revision -1. */
    public static final class Row {
        public final String value;
        public final long revision;

        Row(String value, long revision) {
            this.value = value;
            this.revision = revision;
        }
    }

    public static Row read(String name) throws Exception {
        Method query = method("query");
        Uri uri = Uri.parse("content://" + AUTHORITY + "/system/" + name);
        Object[] args = arguments(query, new String[0], uri, new String[]{"_id", "value"}, null);
        try (Cursor cursor = (Cursor) query.invoke(provider(), args)) {
            if (cursor == null) {
                throw new IllegalStateException("settings: no answer");
            }
            if (!cursor.moveToFirst()) {
                return new Row(null, -1);
            }
            return new Row(cursor.getString(1), cursor.getLong(0));
        }
    }

    public static void put(String name, String value) throws Exception {
        Bundle extras = new Bundle();
        extras.putString("value", value);
        extras.putInt("_user", 0);
        Method call = method("call");
        call.invoke(provider(), arguments(call, new String[]{AUTHORITY, "PUT_system", name}, null, null, extras));
    }

    private static synchronized Object provider() throws Exception {
        if (provider == null) {
            Object activities = Class.forName("android.app.ActivityManager").getMethod("getService").invoke(null);
            Object holder = Class.forName("android.app.IActivityManager")
                    .getMethod("getContentProviderExternal", String.class, int.class, IBinder.class, String.class)
                    .invoke(activities, AUTHORITY, 0, new Binder(), "kasamirror");        // the system lets go of it when this process ends
            if (holder == null) {
                throw new IllegalStateException("settings: not available");
            }
            provider = holder.getClass().getField("provider").get(holder);
        }
        return provider;
    }

    /** The fullest form of the call: shorter, older forms of the same name leave out who asks or which provider is meant. */
    private static Method method(String name) throws Exception {
        Method fullest = null;
        for (Method m : Class.forName("android.content.IContentProvider").getMethods()) {
            if (m.getName().equals(name) && (fullest == null || m.getParameterTypes().length > fullest.getParameterTypes().length)) {
                fullest = m;
            }
        }
        if (fullest == null) {
            throw new NoSuchMethodException("IContentProvider." + name);
        }
        return fullest;
    }

    /**
     * The signature differs between Android versions only in how the caller is named (a package name, a package name and a tag, or
     * an attribution source), always before the rest. So the parameters are filled by their kinds: `last` are the final string
     * parameters; a string before them is first the shell package, then nothing.
     */
    private static Object[] arguments(Method m, String[] last, Uri uri, String[] projection, Bundle extras) throws Exception {
        Class<?>[] types = m.getParameterTypes();
        int strings = 0;
        for (Class<?> type : types) {
            if (type == String.class) {
                strings++;
            }
        }
        Object[] args = new Object[types.length];
        int seen = 0;
        for (int i = 0; i < types.length; i++) {
            if (types[i] == String.class) {
                int fromEnd = seen - (strings - last.length);
                args[i] = fromEnd >= 0 ? last[fromEnd] : seen == 0 ? ShellContext.PACKAGE : null;
                seen++;
            } else if (types[i] == Uri.class) {
                args[i] = uri;
            } else if (types[i] == String[].class) {
                args[i] = projection;
            } else if (types[i] == Bundle.class) {
                args[i] = extras;
            } else if (types[i].getName().equals("android.content.AttributionSource")) {
                args[i] = SystemContext.shell().getAttributionSource();
            }
        }
        return args;
    }
}
