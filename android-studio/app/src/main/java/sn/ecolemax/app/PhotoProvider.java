package sn.ecolemax.app;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;

/**
 * Petit fournisseur de contenu (sans aucune dependance externe) qui expose
 * le fichier de sortie de l'appareil photo a l'application appareil photo.
 *
 * Sans lui, l'intent ACTION_IMAGE_CAPTURE ne peut pas ecrire la photo en pleine
 * resolution sur Android 7+ (les URI file:// sont interdites).
 */
public class PhotoProvider extends ContentProvider {

    public static final String AUTHORITE = "sn.ecolemax.app.photos";
    public static final String NOM_FICHIER = "ecolemax_photo.jpg";

    /** Fichier de destination de la photo (dans le cache de l'application). */
    public static File fichierPhoto(Context ctx) {
        File dossier = new File(ctx.getCacheDir(), "photos");
        if (!dossier.exists()) {
            dossier.mkdirs();
        }
        return new File(dossier, NOM_FICHIER);
    }

    /** URI a transmettre dans EXTRA_OUTPUT. */
    public static Uri uriPhoto(Context ctx) {
        return Uri.parse("content://" + AUTHORITE + "/" + NOM_FICHIER);
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection,
                        String[] selectionArgs, String sortOrder) {
        File f = fichierPhoto(getContext());
        MatrixCursor curseur = new MatrixCursor(new String[]{
                OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE});
        curseur.addRow(new Object[]{NOM_FICHIER, f.length()});
        return curseur;
    }

    @Override
    public String getType(Uri uri) {
        return "image/jpeg";
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        File f = fichierPhoto(getContext());
        return f.delete() ? 1 : 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection, String[] selectionArgs) {
        return 0;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        File f = fichierPhoto(getContext());
        try {
            if (!f.exists()) {
                f.createNewFile();
            }
        } catch (Exception e) {
            throw new FileNotFoundException("Impossible de creer " + f.getAbsolutePath());
        }
        int drapeaux = ParcelFileDescriptor.parseMode(mode);
        return ParcelFileDescriptor.open(f, drapeaux);
    }
}
