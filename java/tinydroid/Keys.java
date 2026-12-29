package tinydroid;

import android.os.*;
import android.system.keystore2.*;
import java.security.Security;
import java.util.ArrayList;

/**
 * Keystore for Android 17: the service behind KeyStore2. Keys are small files that belong to the app.
 * (Ported to the keystore2 AIDL surface; the old Android 11 IKeystoreService is gone.)
 */
public abstract class Keys extends IKeystoreService.Stub {
    private static boolean ordered;
    /** Called by the runtime before the list of security providers is made: with the two of the keystore, where a phone has them. */
    static Object providers() throws Exception {
        if (!ordered) {
            ordered = true;
            int n = 1;
            ArrayList<String> l = new ArrayList<>();
            for (String p; (p = Security.getProperty("security.provider." + n)) != null; n++) {
                if (p.endsWith(".BouncyCastleProvider")) l.add("android.security.keystore2.AndroidKeyStoreBCWorkaroundProvider");
                l.add(p);
            }
            l.add("android.security.keystore2.AndroidKeyStoreProvider");
            for (int i = 0; i < l.size(); i++) Security.setProperty("security.provider." + (i + 1), l.get(i));
        }
        java.lang.reflect.Method m = sun.security.jca.ProviderList.class.getDeclaredMethod("fromSecurityProperties");
        m.setAccessible(true);
        return Safe.first(m.invoke(null));
    }
}
