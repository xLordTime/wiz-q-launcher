"""Public desktop preferences. Never enumerate private or arbitrary database keys."""
from .settings import BY_KEY, SETTINGS, SETTING_CHOICES, get, set_value


def options(store):
    result = []
    for item in SETTINGS:
        if item.hidden:
            continue
        try:
            value = get(store, item.key)
        except (ValueError, TypeError):
            value = item.default
        if type(value) is not type(item.default):
            value = item.default
        result.append(dict(
            key=item.key, section=item.section, title=item.title, hint=item.help,
            value=value, choices=item.choices, low=item.low, high=item.high,
            labels=[SETTING_CHOICES.get(item.key, {}).get(x, str(x)) for x in item.choices],
        ))
    return result


def manage(paths, store, job):
    action = job.get("action")
    if action == "setting":
        spec = BY_KEY.get(job.get("key"))
        if not spec or spec.hidden:
            raise ValueError("Unbekannte Option")
        set_value(store, spec.key, job.get("value"))
    elif action == "backup":
        store.backup(paths.directory("backups"), get(store, "backup_keep"))
        return "Sicherung erstellt und geprüft."
    elif action == "group":
        name = job["value"].strip()
        if not name or len(name) > 100:
            raise ValueError("Gruppenname ungültig")
        store.add_group(name)
    elif action == "refresh":
        return "Aktualisiert"
    else:
        raise ValueError("Unbekannte Aktion")
    return "Gespeichert"
