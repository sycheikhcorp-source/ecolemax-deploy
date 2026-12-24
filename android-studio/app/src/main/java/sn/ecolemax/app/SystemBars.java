package sn.ecolemax.app;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Insets;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;

/**
 * Gestion du mode bord a bord (obligatoire a partir de targetSdk 35 / Android 15).
 * Classe separee : ses API ne sont chargees que sur Android 11 (API 30) et plus.
 */
final class SystemBars {

    private SystemBars() { }

    static void preparer(final Activity activite, final View vue) {
        final Window fenetre = activite.getWindow();
        fenetre.setStatusBarColor(Color.TRANSPARENT);
        fenetre.setNavigationBarColor(Color.TRANSPARENT);
        fenetre.setDecorFitsSystemWindows(false);
        fenetre.setNavigationBarContrastEnforced(false);

        vue.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                Insets barres = insets.getInsets(
                        WindowInsets.Type.systemBars()
                                | WindowInsets.Type.displayCutout()
                                | WindowInsets.Type.ime());
                v.setPadding(barres.left, barres.top, barres.right, barres.bottom);
                return insets;
            }
        });
        vue.requestApplyInsets();

        WindowInsetsController controleur = fenetre.getInsetsController();
        if (controleur != null) {
            int clair = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
                    | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            controleur.setSystemBarsAppearance(clair, clair);
        }
    }
}
