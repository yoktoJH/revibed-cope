import threading

pause_flag = threading.Event()
mouse_show_flag = threading.Event()
key_show_flag = threading.Event()
velocity_show_flag = threading.Event()

mouse_offset_flag = threading.Event()

# Seek target tick (stored in a list so it can be mutated by reference)
skip_to_tick = [None]
skip_to_tick_lock = threading.Lock()

# Current playback speed (tick rate scale)
tick_rate_scale = [1.0]