package io.voxarc.feed;

import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.provider.CalendarContract;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Android counterparts for the on-device desk. Remote FCM waits on a Firebase project. */
@CapacitorPlugin(name = "VoxarcNative")
public class VoxarcNativePlugin extends Plugin {
    @PluginMethod
    public void indexBriefings(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("indexed", 0);
        call.resolve(ret);
    }

    @PluginMethod
    public void takePendingRoute(PluginCall call) {
        call.resolve(new JSObject());
    }

    @PluginMethod
    public void saveDesk(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("ok", true);
        call.resolve(ret);
    }

    @PluginMethod
    public void registerPush(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("ok", false);
        ret.put("remote", false);
        ret.put("reason", "FCM needs a Firebase project and google-services.json from Ram. Local notifications are used instead.");
        call.resolve(ret);
    }

    @PluginMethod
    public void startDeadline(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("ok", false);
        ret.put("reason", "Lock Screen Live Activities are iPhone only.");
        call.resolve(ret);
    }

    @PluginMethod
    public void endDeadline(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("ok", true);
        call.resolve(ret);
    }

    @PluginMethod
    public void speakBriefing(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("ok", false);
        call.resolve(ret);
    }

    @PluginMethod
    public void stopBriefing(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("ok", true);
        call.resolve(ret);
    }

    @PluginMethod
    public void addCalendar(PluginCall call) {
        String title = call.getString("title", "voxarc deadline");
        String notes = call.getString("notes", "");
        Double startsAt = call.getDouble("startsAt", (double) System.currentTimeMillis());
        long start = startsAt != null ? startsAt.longValue() : System.currentTimeMillis();
        Intent intent = new Intent(Intent.ACTION_INSERT)
            .setData(CalendarContract.Events.CONTENT_URI)
            .putExtra(CalendarContract.Events.TITLE, title)
            .putExtra(CalendarContract.Events.DESCRIPTION, notes)
            .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, start)
            .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, start + 30 * 60 * 1000);
        JSObject ret = new JSObject();
        try {
            getActivity().startActivity(intent);
            ret.put("ok", true);
        } catch (ActivityNotFoundException e) {
            // No calendar app on this device; the web layer falls back to an .ics file.
            ret.put("ok", false);
        }
        call.resolve(ret);
    }

    @PluginMethod
    public void scanDocument(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("ok", false);
        ret.put("text", "");
        ret.put("reason", "On-device document OCR is the iPhone camera. Paste the text to match signals.");
        call.resolve(ret);
    }

    @PluginMethod
    public void unlockNotes(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("ok", false);
        ret.put("reason", "Use the passcode fallback on this device.");
        call.resolve(ret);
    }
}
