package com.limelight;

import android.util.Log;
import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.logging.FileHandler;
import java.util.logging.Logger;

public class LimeLog {
    private static final String TAG = "LimeLog";
    private static final Logger LOGGER = Logger.getLogger(LimeLog.class.getName());
    private static volatile PrintWriter fileWriter;
    private static final SimpleDateFormat sdf = new SimpleDateFormat("HH:mm:ss.SSS", Locale.US);

    /**
     * Call early with context.getExternalFilesDir(null) to enable file logging.
     */
    public static void initFileLog(File dir) {
        try {
            if (dir != null) {
                File logFile = new File(dir, "limelog.txt");
                fileWriter = new PrintWriter(new FileWriter(logFile, false), true);
                fileWriter.println("=== LimeLog started " + sdf.format(new Date()) + " ===");
            }
        } catch (IOException e) {
            Log.e(TAG, "Failed to init file log", e);
        }
    }

    private static void toFile(String level, String msg) {
        PrintWriter w = fileWriter;
        if (w != null) {
            w.println(sdf.format(new Date()) + " " + level + " " + msg);
        }
    }

    public static void info(String msg) {
        Log.i(TAG, msg);
        toFile("I", msg);
        LOGGER.info(msg);
    }

    public static void warning(String msg) {
        Log.w(TAG, msg);
        toFile("W", msg);
        LOGGER.warning(msg);
    }

    public static void severe(String msg) {
        Log.e(TAG, msg);
        toFile("E", msg);
        LOGGER.severe(msg);
    }

    public static void setFileHandler(String fileName) throws IOException {
        LOGGER.addHandler(new FileHandler(fileName));
    }
}
