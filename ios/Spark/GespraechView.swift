import AVFoundation
import SwiftUI

/// Mein Profil → Gespräch (plan ios-nativ Paket 4, Dominik 2026-11-14): the rest of the panel's Ich → Gespräch. The
/// Spark sends only the rows the admin released for this profile (iphone.TALK); a row it does not send is not shown,
/// and it saves only those. The allowed values of a list come from the Spark (`choices`), the words for them stay here
/// like in the panel.
struct GespraechView: View {
    @ObservedObject var m: ProfileModel

    var body: some View {
        Form {
            if let e = m.error { Section { Text(SparkAPI.way(e)).foregroundStyle(Theme.badText) } }
            Section {
                pick("follow", "Rückfrage ohne Weckwort", ["0": "aus", "4": "4 Sekunden", "6": "6 Sekunden", "8": "8 Sekunden", "10": "10 Sekunden"])
                toggle("echo", "Eigene Stimme überhören")
                toggle("auto", "Bei Stille beenden")
                toggle("turn", "Natürlicher Sprecherwechsel")
                toggle("live", "Live-Transkript")
                pick("barge_level", "Empfindlichkeit beim Ins-Wort-Fallen", ["low": "gering", "mid": "mittel", "high": "hoch"])
            } header: { Text("Zuhören") }
            Section {
                toggle("voice_tips", "Tipps beim Sprechen")
                toggle("talk_hints", "Natürliches Gespräch")
                toggle("quelle_sagen", "Quelle ansagen")
                toggle("timing", "Zeiten anzeigen")
            } header: { Text("Antwort") }
            if has("chat_receipts") || has("msg_speaker") || has("msg_all") {
                Section {
                    toggle("chat_receipts", "Lesebestätigung")
                    toggle("chat_push_text", "Text in der Mitteilung")
                    pick("msg_speaker", "Neue Nachrichten auf meinem Lautsprecher", ["off": "nichts sagen", "hint": "nur sagen, von wem", "text": "von wem, Text auf Wunsch vorlesen"])
                    toggle("msg_all", "Nachricht an alle")
                } header: { Text("Chats") }
            }
            Section {
                toggle("devup_night", "Meine Lautsprecher nachts aktualisieren")
                toggle("rate_back", "Sagen, wenn es behoben ist")
                toggle("unklar_anon", "Unklare Fragen anonym zur Verbesserung")
            } header: { Text("Weiteres") } footer: {
                Text(SparkAPI.way(String(localized: "Was hier fehlt, hat der Admin nicht freigegeben. Ton, Rollen, wer mir schreiben darf und mein Name im Anfragen-Log: im Browser unter Ich → Gespräch.")))
            }
        }
        .navigationTitle("Gespräch")
    }

    private func has(_ key: String) -> Bool { m.s[key] != nil }

    @ViewBuilder private func toggle(_ key: String, _ title: LocalizedStringKey) -> some View {
        if has(key) { Toggle(title, isOn: m.bool(key)) }
    }

    /// a list row: only the values the Spark allows, in its order; a value without a word here shows as it is
    @ViewBuilder private func pick(_ key: String, _ title: LocalizedStringKey, _ words: [String: LocalizedStringKey]) -> some View {
        if has(key) {
            Picker(title, selection: Binding(get: { "\(m.s[key] ?? "")" }, set: { m.set(key, $0) })) {
                ForEach(m.choices[key] ?? [], id: \.self) { v in
                    if let w = words[v] { Text(w).tag(v) } else { Text(verbatim: v).tag(v) }
                }
            }
        }
    }
}
