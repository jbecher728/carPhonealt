#VERSION: 4
#DATE: 2026-11-04
class SpeedDial:
    def __init__(self):
        self.filename = "/Phonebooks/speeddial_.txt"
        self.records = {} 

    def set_filename(self, mac_address):
        self.filename = "/Phonebooks/speeddial_" + mac_address + ".txt"
        self.load_file()

    def load_file(self):
        self.records = {}
        try:
            with open(self.filename, "r") as f:
                for line in f:
                    parts = line.strip().split("\t")
                    if len(parts) == 3:
                        index, name, number = parts
                        self.records[index] = [name, number]
        except OSError:
            self.save_contact("1", "Siri", "siri")

    def get_contact(self, key):
        return self.records.get(str(key))

    def save_contact(self, key, name, number):
        self.records[str(key)] = [name, number]

        try:
            with open(self.filename, "r"):
                pass
        except OSError:
            if "1" not in self.records:
                self.records["1"] = ["Siri", "siri"]
        
        try:
            with open(self.filename, "w") as f:
                for k in sorted(self.records.keys()):
                    name_val, num_val = self.records[k]
                    f.write(f"{k}\t{name_val}\t{num_val}\n")
        except Exception as e:
            print("Error saving SpeedDial:", e)