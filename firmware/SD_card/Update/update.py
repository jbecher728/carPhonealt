#VERSION: 4
#DATE: 2026-11-04
import uos

def _is_dir(path):
    try:
        # MicroPython: bit 0x4000 = directory
        return (uos.stat(path)[0] & 0x4000) != 0
    except:
        return False

def _mkdir_p(path):
    if not path or path == "/":
        return
    parts = path.strip("/").split("/")
    cur = ""
    for p in parts:
        cur = cur + "/" + p
        try:
            uos.mkdir(cur)
        except:
            pass

def _copy_file(src, dst):
    with open(src, "rb") as fsrc:
        with open(dst, "wb") as fdst:
            while True:
                b = fsrc.read(512)
                if not b:
                    break
                fdst.write(b)

def install_update(src_root="/sd/Update", dst_root="/"):
    try:
        uos.listdir(src_root)
    except:
        return False

    stack = [src_root]
    while stack:
        cur = stack.pop()
        for name in uos.listdir(cur):
            if name.startswith("._"):
                continue

            src = cur + "/" + name
            rel = src[len(src_root):]          # ex: /Views/view1.py
            dst = dst_root + rel               # ex: /Views/view1.py

            if _is_dir(src):
                _mkdir_p(dst)
                stack.append(src)
            else:
                parent = dst.rsplit("/", 1)[0] or "/"
                _mkdir_p(parent)
                print("Updating", dst)
                try:
                    _copy_file(src, dst)
                except Exception as e:
                    print("Failed updating", dst, ":", e)

    return True