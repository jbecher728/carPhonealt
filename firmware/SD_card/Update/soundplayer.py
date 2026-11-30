#VERSION: 4
#DATE: 2026-11-04
import wave
import uctypes
from myDMA import myDMA
from myPWM import myPWM
from machine import Pin, idle

@micropython.asm_thumb
def convert2PWM(r0, r1, r2):
    mov(r3, 1)
    mov(r4, 15)
    lsl(r3, r4)
    mov(r4, 255)
    cmp(r2, 10)
    bne(PWM8BITS)
    lsl(r4, r4, 2)
    add(r4, r4, 3)
    mov(r5, 6)
    b(loop)
    label(PWM8BITS)
    mov(r5, 8)
    label(loop)
    ldrh(r2, [r0, 0])
    add(r2, r2, r3)
    lsr(r2, r5)
    and_(r2, r4)
    strh(r2, [r0, 0])
    add(r0, 2)
    sub(r1, 1)
    bgt(loop)

@micropython.asm_thumb
def interleavebytes(r0, r1, r2):
    label(loop)
    ldrh(r3, [r0, 0])
    strh(r3, [r1, 0])
    add(r1, 2)
    strh(r3, [r1, 0])
    add(r1, 2)
    add(r0, 2)
    sub(r2, 1)
    bgt(loop)

class soundPlayer:
    def __init__(self, leftPin=Pin(22),
                 dma0Channel=10, dma1Channel=11, dmaTimer=3, pwmBits=10):
        self.pwmBits = pwmBits
        self.PWM_DIVIDER = 1
        self.PWM_TOP = 1023 if pwmBits == 10 else 255
        self.PWM_HALF = self.PWM_TOP // 2

        self.leftPWM = myPWM(leftPin, divider=self.PWM_DIVIDER, top=self.PWM_TOP)
        self.leftPWM.duty(self.PWM_HALF)

        self.dma0Channel = dma0Channel
        self.dma1Channel = dma1Channel
        self.dmaTimer = dmaTimer
        self._stop = False
        self._playing = False
        self._gen = 0
        nbFrame = 2048
        self.bufA = bytearray(nbFrame * 4)
        self.bufB = bytearray(nbFrame * 4)
        self.tmp  = bytearray(nbFrame * 2)

    def stop(self):
        self._stop = True
        self._playing = False
        try:
            self.dma0.abort()
            self.dma1.abort()
        except:
            pass

    def play(self, filename, poll=None):
        self._gen += 1
        gen = self._gen
        self._stop = False
        try:
            f = wave.open(filename, 'rb')
        except Exception as e:
            print(e, "Failed opening:", filename)
            return False
        self._playing = True
        rate = f.getframerate()
        channels = f.getnchannels()
        frameCount = f.getnframes()
        DMAunitSize = 4
        nbFrame = 2048
        nbData = nbFrame * 2

        if rate == 44100:
            self.dma0 = myDMA(self.dma0Channel, timer=self.dmaTimer, clock_MUL=15, clock_DIV=42517)
        else:
            self.dma0 = myDMA(self.dma0Channel, timer=self.dmaTimer, clock_MUL=rate // 2000, clock_DIV=62500)
        self.dma1 = myDMA(self.dma1Channel, timer=self.dmaTimer)

        self.dma0.setCtrl(src_inc=True, dst_inc=False, data_size=DMAunitSize, chainTo=self.dma1.channel)
        self.dma1.setCtrl(src_inc=True, dst_inc=False, data_size=DMAunitSize, chainTo=self.dma0.channel)

        bufA = self.bufA
        bufB = self.bufB
        tmp  = self.tmp

        toggle = True
        first = True
        frames_left = frameCount

        try:
            while frames_left > 0 and not self._stop and gen == self._gen:
                if frames_left < nbFrame:
                    nbFrame = frames_left
                    nbData = nbFrame * 2

                src = bufA if toggle else bufB

                if channels == 1:
                    f.readinto(tmp, nbFrame)
                    interleavebytes(uctypes.addressof(tmp), uctypes.addressof(src), nbFrame)
                else:
                    f.readinto(src, nbFrame)

                convert2PWM(uctypes.addressof(src), nbData, self.pwmBits)
                dma_active = self.dma0 if toggle else self.dma1
                dma_next = self.dma1 if toggle else self.dma0

                dma_next.move(uctypes.addressof(src), self.leftPWM.PWM_CC, nbFrame * DMAunitSize)

                while dma_active.isBusy() and gen == self._gen:
                    if poll: poll()
                    idle()

                if first:
                    dma_next.start()
                    first = False

                toggle = not toggle
                frames_left -= nbFrame

            # stop DMA cleanly
            self.dma0.pause()
            self.dma1.pause()

        finally:
            try: self.dma0.pause()
            except: pass
            try: self.dma1.pause()
            except: pass
            try: f.close()
            except: pass
            self._playing = False

