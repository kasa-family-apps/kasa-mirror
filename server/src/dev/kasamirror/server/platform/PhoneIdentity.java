// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 KASA Family Apps (Emre Doğan)
package dev.kasamirror.server.platform;

/** The phone's own serial number, as `getprop ro.serialno` says it ("" when it does not). */
public final class PhoneIdentity {
    private PhoneIdentity() {
    }

    public static String serial() {
        try {
            return (String) Class.forName("android.os.SystemProperties").getMethod("get", String.class).invoke(null, "ro.serialno");
        } catch (Throwable t) {
            return "";
        }
    }
}
