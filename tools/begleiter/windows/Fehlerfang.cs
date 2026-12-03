using System.Diagnostics;

namespace SparkBegleiter;

/// <summary>
/// Fängt Fehler ab, die sonst das ganze Programm beenden (Dominik 2026-12-03: „die Begleiter-App schließt sich
/// immer wieder direkt nach einem Klick auf eine Schaltfläche“). Ein Fehler in einem Klick, einem Zeitgeber oder
/// einer Hintergrundaufgabe landet mit Art und Stapel in <c>%LOCALAPPDATA%\Spark Begleiter\fehler.log</c>; das
/// Programm läuft weiter und sagt es einmal mit einem Hinweis (Klick darauf öffnet das Protokoll). Die Datei bleibt
/// auf dem Rechner, nichts davon geht an den Spark.
/// </summary>
internal static class Fehlerfang
{
    /// <summary>Größer wird das Protokoll nicht: dann beginnt es neu (die alte Fassung bleibt als fehler.alt.log).</summary>
    internal const long MaxBytes = 256 * 1024;

    /// <summary>Höchstens ein Hinweis in dieser Zeit, auch wenn derselbe Fehler bei jedem Takt wiederkommt.</summary>
    internal static readonly TimeSpan NoteGap = TimeSpan.FromMinutes(1);

    private static readonly object Gate = new();
    private static long _lastNote = long.MinValue;
    private static long _lastObservation = long.MinValue;

    /// <summary>Der Hinweis an die Oberfläche (setzt das Tray-Programm); läuft im UI-Thread.</summary>
    public static Action<string>? Reported { get; set; }

    public static string LogPath => Path.Combine(AppConfig.LocalFolder, "fehler.log");

    /// <summary>Einmal beim Start, bevor das erste Fenster entsteht.</summary>
    public static void Install()
    {
        Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
        Application.ThreadException += (_, e) => Caught("klick", e.Exception);
        TaskScheduler.UnobservedTaskException += (_, e) =>
        {
            Write("aufgabe", e.Exception);
            e.SetObserved();
        };

        // Fehler außerhalb des UI-Threads beenden das Programm trotzdem; wenigstens steht dann im Protokoll, warum.
        AppDomain.CurrentDomain.UnhandledException += (_, e) => Write("ende", e.ExceptionObject as Exception);
    }

    /// <summary>Ein abgefangener Fehler im UI-Thread: aufschreiben, höchstens einmal pro Minute Bescheid sagen.</summary>
    private static void Caught(string where, Exception ex)
    {
        Write(where, ex);
        long now = Environment.TickCount64;
        if (now - _lastNote < (long)NoteGap.TotalMilliseconds)
        {
            return;
        }

        _lastNote = now;
        try
        {
            Reported?.Invoke("Da ist etwas schiefgegangen, der Begleiter läuft weiter. Klick hier zeigt das Fehlerprotokoll.");
        }
        catch (Exception inner) when (inner is not OutOfMemoryException)
        {
            Write("hinweis", inner);
        }
    }

    /// <summary>Eine Zeile Kopf (Zeit, Ort, Version) und der Fehler samt Stapel; schlägt das Schreiben fehl, nichts.</summary>
    internal static void Write(string where, Exception? ex, string? text = null)
    {
        try
        {
            lock (Gate)
            {
                Directory.CreateDirectory(AppConfig.LocalFolder);
                var file = new FileInfo(LogPath);
                if (file.Exists && file.Length > MaxBytes)
                {
                    File.Move(LogPath, Path.Combine(AppConfig.LocalFolder, "fehler.alt.log"), overwrite: true);
                }

                string head = $"{DateTime.Now:yyyy-MM-dd HH:mm:ss} {where} Version {Updater.CurrentText} {System.Runtime.InteropServices.RuntimeInformation.ProcessArchitecture}";
                File.AppendAllText(LogPath, head + Environment.NewLine + (ex?.ToString() ?? text ?? "(ohne Angabe)") + Environment.NewLine + Environment.NewLine);
            }
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or System.Security.SecurityException)
        {
            // kein Protokoll möglich: das Programm soll deshalb nicht auch noch stehen bleiben
        }
    }

    /// <summary>Eine Beobachtung ohne Fehler (z. B. wer dem Begleiter-Fenster den Fokus nahm), höchstens einmal pro Minute.</summary>
    internal static void Note(string where, string text)
    {
        long now = Environment.TickCount64;
        if (now - _lastObservation < (long)NoteGap.TotalMilliseconds)
        {
            return;
        }

        _lastObservation = now;
        Write(where, null, text);
    }

    /// <summary>Öffnet das Protokoll im Standard-Editor (Klick auf den Hinweis).</summary>
    public static void OpenLog()
    {
        if (!File.Exists(LogPath))
        {
            return;
        }

        try
        {
            Process.Start(new ProcessStartInfo("notepad.exe", $"\"{LogPath}\"") { UseShellExecute = false })?.Dispose();
        }
        catch (Exception e) when (e is System.ComponentModel.Win32Exception or InvalidOperationException)
        {
            // kein Editor: das Protokoll bleibt trotzdem unter %LOCALAPPDATA%\Spark Begleiter liegen
        }
    }
}
