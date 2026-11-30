#VERSION: 4
#DATE: 2026-11-04
import ujson as json

def access_setting(setting_type, data_to_write=None, filename='memory.json'):
    try:
        try:
            with open(filename, 'r') as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        #Read mode
        if data_to_write is None:
            return data.get(setting_type, None)

        # Write mode
        data[setting_type] = data_to_write
        with open(filename, 'w') as f:
            json.dump(data, f)
        return True

    except Exception as e:
        print(f"[ERROR] access_setting({setting_type}): {e}")
        return False


