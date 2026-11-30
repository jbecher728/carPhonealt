#VERSION: 4
#DATE: 2026-11-04
from machine import unique_id
import binascii
import uos
import ujson

class PhoneBook:
    def __init__(self):
        self.index = 0
        self.matches = []
        self.filename = "/Phonebooks/phonebook_.txt"
        self.index_filename = "/Phonebooks/phonebook_index_.json"
        self.raw_data = []
        self.last_query = ""
        self.letter_index = {}
        self.index_loaded = False
        self.trans_table = None
        self.total_contacts = 0
        self.contacts_parsed = 0
        self.calls = []
        self.build_translation_table()
    
    def build_translation_table(self):
        trans = {}
        for src, dst in [
            ("àáâäãåā", "a"), ("çćč", "c"), ("ďđ", "d"),
            ("èéêëēėę", "e"), ("ìíîïī", "i"), ("ñń", "n"),
            ("òóôöõøō", "o"), ("ùúûüū", "u"), ("ÿý", "y"),
            ("žźż", "z")
        ]:
            for ch in src:
                trans[ord(ch)] = dst
        trans[ord("œ")] = "oe"
        trans[ord("æ")] = "ae"
        self.trans_table = trans
    
    def set_filename(self, mac_address):
        self.filename = "/Phonebooks/phonebook_" + mac_address + ".txt"
        self.index_filename = "/Phonebooks/phonebook_index_" + mac_address + ".json"
        self.index_loaded = False
        self.letter_index = {}
    
    def delete_phonebooks(self):
        for f in uos.listdir("/Phonebooks/"):
            if f.startswith("phonebook_") or f.startswith("speeddial_"):
                try:
                    uos.remove("/Phonebooks/" + f)
                except:
                    pass
            
    def create_file(self):
        with open(self.filename, "w") as f:
            pass
        self.prepend_contact("Applications", "applications")
        self.letter_index = {}
        self.save_index()
        
    def normalize_name(self, s):
        if not s:
            return s
        result = []
        for char in s:
            code = ord(char)
            if code in self.trans_table:
                result.append(self.trans_table[code])
            else:
                result.append(char)
        return ''.join(result)

    def reset(self):
        try:
            with open(self.filename, "wb") as f:
                pass
            self.letter_index = {}
            self.save_index()
        except Exception as e:
            print("Error while resetting the PhoneBook:", e)
    
    def start_download(self):
        self.download_file = None
        self.stream_buffer = bytearray()
        self.total_contacts = 0
        self.contacts_parsed = 0
        try:
            self.download_file = open(self.filename, "wb")
        except Exception as e:
            print("Error opening file:", e)
            
    def is_international(self, num):
        if not num:
            return False
        if num[0:1] == b'0':
            return False
        if len(num) < 7: 
            return False
        if len(num) > 15:         
            return False
        return True

    def accumulate(self, chunk):
        if not self.download_file:
            return
        self.stream_buffer.extend(chunk)
        i = 0
        while i < len(self.stream_buffer) - 10:
            if self.stream_buffer[i] != 0xff:
                i += 1
                continue
            
            start_name = i + 1
            end_name = self.stream_buffer.find(b'\xff', start_name)
            if end_name == -1:
                break
            
            name = self.stream_buffer[start_name:end_name]
            if b'\r\n' in name:
                i += 1
                continue
            
            start_num = end_name + 1
            end_num = self.stream_buffer.find(b'\r\n', start_num)
            if end_num == -1:
                break
            
            number = self.stream_buffer[start_num:end_num]
            
            if self.valid_name(name) and self.valid_number(number):
                name_clean = name.replace(b'\t', b' ').strip()
                number_clean = number.strip()
                if self.is_international(number_clean):
                    number_clean = b'+' + number_clean
                if name_clean and number_clean:
                    try:
                        self.download_file.write(name_clean + b'\t' + number_clean + b'\n')
                        self.contacts_parsed += 1
                    except:
                        pass
            
            i = end_num + 2
        
        self.stream_buffer = self.stream_buffer[i:]
    
    def start_calls(self):
        self.calls = []
        self.stream_buffer = bytearray()

    def accumulate_calls(self, chunk):
        self.stream_buffer.extend(chunk)
        while True:
            end = self.stream_buffer.find(b'\r\n')
            if end < 0:
                return
            line = bytes(self.stream_buffer[:end])
            self.stream_buffer = self.stream_buffer[end + 2:]
            parts = line.split(b'\xff')
            if line[:8] != b'+PBDATA=' or len(parts) < 3 or len(self.calls) >= 8:
                continue
            name = parts[1].replace(b'\t', b' ').strip()
            number = parts[2].strip()
            if not self.valid_number(number):
                continue
            if number[0:1] != b'+' and self.is_international(number):
                number = b'+' + number
            if not self.valid_name(name):
                name = number
            stamp = parts[3].decode("latin-1", "replace") if len(parts) > 3 else ""
            kind = line[8:9].decode("latin-1", "replace")
            try:
                self.calls.append([name.decode("utf-8"), number.decode("utf-8"), stamp, kind])
            except Exception:
                self.calls.append([name.decode("latin-1", "replace"), number.decode("latin-1", "replace"), stamp, kind])

    def save(self):
        try:
            if self.download_file:
                self.download_file.close()
                self.download_file = None
            self.stream_buffer = bytearray()
            self._strip_leading_out_of_order()
            self.build_index()
        except Exception as e:
            print("Save error:", e)

    def _strip_leading_out_of_order(self):
        try:
            with open(self.filename, "rb") as f:
                line1 = f.readline()
                line2 = f.readline()
            if not line1 or not line2 or b"\t" not in line1 or b"\t" not in line2:
                return
            n1 = self.normalize_name(line1.split(b"\t", 1)[0].decode("utf-8", "ignore")).lower()
            n2 = self.normalize_name(line2.split(b"\t", 1)[0].decode("utf-8", "ignore")).lower()
            if n1 <= n2:
                return
            print("Removing out-of-order leading contact:", n1)
            temp = self.filename + ".tmp"
            with open(self.filename, "rb") as src:
                src.readline()  # skip first line
                with open(temp, "wb") as dst:
                    while True:
                        chunk = src.read(512)
                        if not chunk:
                            break
                        dst.write(chunk)
            uos.remove(self.filename)
            uos.rename(temp, self.filename)
        except Exception as e:
            print("Strip leading contact error:", e)
    
    def valid_name(self, name):
        if len(name) < 2:
            return False
        digits = sum(1 for c in name if 48 <= c <= 57)
        if digits == len(name):
            return False
        if b'+PB' in name:
            return False
        return True
    
    def valid_number(self, number):
        digits = sum(1 for c in number if 48 <= c <= 57)
        if digits < 3 or len(number) < 3 or len(number) > 20:
            return False
        for c in number:
            if not (48 <= c <= 57 or c in (32, 43, 45, 40, 41, 47)):
                return False
        return True

    def prepend_contact(self, name, number):
        try:
            entry = name.encode("utf-8") + b"\t" + number.encode("utf-8") + b"\n"
            temp_file = self.filename + ".tmp"
            
            # Vérifier si déjà présent (première ligne seulement)
            try:
                with open(self.filename, "rb") as f:
                    first_line = f.readline()
                    if entry == first_line:
                        return
            except OSError:
                pass
            
            # Écrire dans temp: Siri puis tout le reste
            with open(temp_file, "wb") as temp:
                temp.write(entry)
                try:
                    with open(self.filename, "rb") as src:
                        while True:
                            chunk = src.read(512)
                            if not chunk:
                                break
                            temp.write(chunk)
                except OSError:
                    pass
            
            # Remplacer
            try:
                uos.remove(self.filename)
            except:
                pass
            uos.rename(temp_file, self.filename)
            self.build_index()
        except Exception as e:
            print("Error while prepending contact:", e)

    def get_contact_at_index(self, index, amount=4):
        out = []
        try:
            with open(self.filename, "rb") as f:
                for _ in range(index):
                    if not f.readline():
                        return out
                for _ in range(amount):
                    line = f.readline()
                    if not line:
                        break
                    line = line.strip(b"\r\n")
                    if not line:
                        continue
                    try:
                        name_b, number_b = line.split(b"\t", 1)
                    except ValueError:
                        continue
                    try:
                        name = name_b.decode("utf-8")
                        number = number_b.decode("utf-8")
                    except Exception:
                        name = name_b.decode("latin-1", "replace")
                        number = number_b.decode("latin-1", "replace")
                    out.append([name, number])
        except Exception as e:
            if getattr(e, "errno", None) == 2:
                self.create_file()
                return self.get_contact_at_index(index, amount)
            else:
                print("Error while getting contact at index", index, ':', e)
        return out

    def load_index(self):
        if self.index_loaded:
            return True
        try:
            with open(self.index_filename, "r") as f:
                self.letter_index = ujson.load(f)
            self.index_loaded = True
            return True
        except Exception as e:
            self.letter_index = {}
            self.index_loaded = False
            return False
    
    def save_index(self):
        try:
            with open(self.index_filename, "w") as f:
                ujson.dump(self.letter_index, f)
        except Exception as e:
            print("Error saving index:", e)
    
    def build_index(self):
        self.letter_index = {}
        try:
            with open(self.filename, "rb") as f:
                pos = 0
                while True:
                    line = f.readline()
                    if not line:
                        break
                    if b"\t" in line:
                        parts = line.split(b"\t", 1)
                        name_b = parts[0]
                        number_b = parts[1].strip() if len(parts) > 1 else b""
                        if name_b and self.valid_number(number_b):
                            try:
                                name = name_b.decode("utf-8", "ignore")
                                normalized = self.normalize_name(name).lower()
                                if normalized:
                                    first_char = normalized[0]
                                    if first_char not in self.letter_index:
                                        self.letter_index[first_char] = pos
                            except Exception:
                                pass
                    pos = f.tell()
            self.index_loaded = True
            self.save_index()
            print("Index built:", len(self.letter_index))
        except Exception as e:
            print("Index build error:", e)
    
    def binary_search_range(self, query, limit=100):
        q = query.strip().lower()
        if not q:
            return []
        
        if not self.index_loaded:
            if not self.load_index():
                self.build_index()
        
        results = []
        try:
            with open(self.filename, "rb") as f:
                first_char = q[0]
                start_pos = self.letter_index.get(first_char, 0)
                
                if first_char not in self.letter_index:
                    next_letters = sorted([k for k in self.letter_index.keys() if k > first_char])
                    if next_letters:
                        return []
                    else:
                        sorted_letters = sorted(self.letter_index.keys())
                        if sorted_letters and sorted_letters[-1] < first_char:
                            start_pos = self.letter_index[sorted_letters[-1]]
                
                f.seek(start_pos)
                found_match = False
                
                while True:
                    line = f.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line or b"\t" not in line:
                        continue
                    
                    try:
                        name_b, number_b = line.split(b"\t", 1)
                        name = name_b.decode("utf-8", "ignore")
                        normalized = self.normalize_name(name).lower()
                        
                        if normalized and normalized[0] > first_char and found_match:
                            break
                        
                        if q in normalized:
                            found_match = True
                            number = number_b.decode("utf-8", "ignore").strip()
                            results.append((name, number))
                            if len(results) >= limit:
                                break
                        elif found_match and normalized > q + "z":
                            break
                    except Exception as e:
                        continue
                        
        except Exception as e:
            if getattr(e, "errno", None) == 2:
                self.create_file()
                return self.binary_search_range(query, limit)
            else:
                print("Binary search error:", e)
        
        return results
    
    def search(self, query, limit=100):
        q = (query or "").strip().lower()
        if not q:
            self.matches = []
            self.last_query = ""
            return []

        try:
            if (self.last_query and self.matches and 
                len(q) > len(self.last_query) and 
                q.startswith(self.last_query)):
                new_matches = []
                for name, number in self.matches:
                    n = self.normalize_name(name).lower()
                    if q in n:
                        new_matches.append((name, number))
                        if len(new_matches) >= limit:
                            break
                self.matches = new_matches
            else:
                self.matches = self.binary_search_range(q, limit)
            
            self.last_query = q

        except Exception as e:
            print("Search error:", e)
            self.matches = []

        return self.matches