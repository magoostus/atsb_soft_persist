# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""What stands in a list of frames in the place of a frame: orders to the bench (sim/tb_top.v). test_top.py writes them into rx.hex."""
PAUSE = object()                         # in the list of frames: pause (tenths of a ms)
GRID = object()                          # until the sample counter is a multiple of 512 and so many more
SERVER = object()                        # order to the audio server of the bench (resume.py)
