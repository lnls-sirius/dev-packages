"""Multimeter driver for Keithley instruments."""

import numpy as _np
import socket as _socket
import functools as _functools
import time as _time


def _ensure_connection(func):
    """Ensure the socket is connected before executing the method."""
    @_functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        connect_here = self._socket is None
        if connect_here:
            self.connect()
        try:
            return func(self, *args, **kwargs)
        finally:
            if connect_here:
                self.disconnect()
    return wrapper


class Multimeter:
    """Configuration for a multimeter.

    Stores the connection parameters and channel signal mapping for
    a multimeter, along with the measurement statistics settings
    to be used.
    """

    def __init__(
        self,
        ipaddr,
        port=5025,
        label=None,
        model=None,
    ):
        """Initialize the Multimeter instance.

        Args:
            ipaddr (str): IP address used to connect to the multimeter.
            port (int): Port used to connect to the multimeter.
            label (str, optional): Identifier label for the multimeter.
                Defaults to None.
            model (str, optional): Model name of the multimeter.
                Defaults to None.
        """
        self.ipaddr = ipaddr
        self.port = port
        self.label = label
        self.model = model

    def __str__(self):
        """Return a human-readable summary of the multimeter configuration.

        Returns:
            str: Multi-line string listing label, ipaddr,
            port, and model.
        """
        strs = ''
        strs += f'{"label":<15s}: {self.label}'
        strs += f'\n{"ipaddr":<15s}: {self.ipaddr}'
        strs += f'\n{"port":<15s}: {self.port}'
        strs += f'\n{"model":<15s}: {self.model}'
        return strs


class Keithley(Multimeter):
    """Oscilloscope driver for Keithley instruments.

    Extends Multimeter with socket-based TSP communication to connect,
    read measurement statistics, and acquire raw waveform data.
    """

    SOCKET_TIMEOUT = 10  # [s]

    def __init__(self, trigger_delay=0, setup_steps=None, *args, **kwargs):
        """Initialize the Keithley instance.

        Args:
            trigger_delay (float, optional): Delay for the trigger signal.
            setup_steps (list, optional): List of setup steps for the instrument
            *args: Positional arguments forwarded to Multimeter.__init__.
            **kwargs: Keyword arguments forwarded to Multimeter.__init__.

        """
        Multimeter.__init__(self, *args, **kwargs)
        self._socket = None
        self._trigger_delay = trigger_delay
        if not setup_steps:
            self.setup_steps = [
            #Abort previous model and clear errors
            ("Resetting instrument to clean defaults", "reset()"),
            ("Aborting previous trigger states", "trigger.model.abort()"),
            ("Clearing error queue", "errorqueue.clear()"),
            ("Clearing global trigger state", "trigger.clear()"),
            ("Wiping internal trigger model memory", "trigger.model.load('Empty')"),
            #Setting up digitizer
            ("Setting digitize function to voltage", "dmm.digitize.func = dmm.FUNC_DIGITIZE_VOLTAGE"),
            #Buffer settings to read data
            ("Clearing buffer 1", "defbuffer1.clear()"),
            ("Setting buffer 1 capacity", "defbuffer1.capacity = 10000"),
            #Trigger model setup
            ## Block 1: Wait for external trigger
            ("Setting Block 1 (Wait)", "trigger.model.setblock(1, trigger.BLOCK_WAIT, trigger.EVENT_EXTERNAL, trigger.CLEAR_ENTER)"),
            ## Block 2: Set delay between trigger and signal acquisition
            ("Setting Block 2 (Delay)", f"trigger.model.setblock(2, trigger.BLOCK_DELAY_CONSTANT, {self._trigger_delay})"),
            ## Block 3: Capture exactly 394 samples
            ("Setting Block 3 (Digitize)", "trigger.model.setblock(3, trigger.BLOCK_DIGITIZE, defbuffer1, 394)"),
            ## Block 4: 0.25-second hold-off window to allow pulse to drop down to 0V
            ("Setting Block 4 (Hold-off Delay)", "trigger.model.setblock(4, trigger.BLOCK_DELAY_CONSTANT, 0.25)"),
            ## Block 5: Loop back to Block 1
            ("Setting Block 5 (Counter Loop)", "trigger.model.setblock(5, trigger.BLOCK_BRANCH_COUNTER, 1, 1)"),
            #Initiate trigger model
            ("Initiating trigger model", "trigger.model.initiate()")
            ]
        else:
            self.setup_steps = setup_steps

    def connect(self):
        """Open a TCP socket connection to the multimeter."""
        if self._socket is not None:
            self.disconnect()
        self._socket = _socket.socket(
            _socket.AF_INET,  # Internet
            _socket.SOCK_STREAM,  # TCP
        )
        self._socket.settimeout(Keithley.SOCKET_TIMEOUT)
        self._socket.connect((self.ipaddr, self.port))

    def disconnect(self):
        """Close the TCP socket connection to the multimeter, if open."""
        if self._socket:
            self._socket.close()
            self._socket = None

    @_ensure_connection
    def get_identification(self):
        """Query and return the identification string (*IDN?) from the scope.

        Returns:
            str or None: Instrument identification response (e.g.
            'KEYSIGHT TECHNOLOGIES,DSOS104A,MY12345678,06.74.01101'),
            or None if no response was received.

        """
        return self._cmd_send(b"*IDN?\n", get_res=True)

    def configure_trigger(self, debug=False):
        """Configure the trigger model for high-speed digitization."""
        print(f"Opening raw network socket to Keithley at {self.ipaddr}:{self.port}...")

        # Setting language to TSP
        self._cmd_send(b"*LANG TSP\n")

        _time.sleep(1.5)
        self.disconnect()
        self.connect()

        # Clearing error queue
        self._cmd_send(b"errorqueue.clear()\n")
        _time.sleep(0.1)

        print("\nUploading high-speed digitizer block configurations...")

        # Processing each command step by step
        for description, command in self.setup_steps:
            self._cmd_send(f"{command}\n".encode('utf-8'))
            _time.sleep(0.1)

            # Read error state to keep the hardware and python link synchronised
            if debug:
                error_response = self._cmd_send(b"print(errorqueue.next())\n", get_res=True)

                if not error_response.startswith("0\t"):
                    print(f"ERROR at [{description}]: {error_response}")

        print("\nConfiguration applied successfully! Instrument is armed.")
        print("Awaiting external trigger to complete data capture...")

    @_ensure_connection
    def get_data_multimeter(self):
        """Retrieve the latest 394 readings from the multimeter's buffer."""
        while True:
            # Ask the instrument how many total readings are currently in the buffer
            current_count = self._cmd_send(
                b"print(defbuffer1.n)\n", get_res=True
            )
            current_count = int(float(current_count))

            # Check if a new chunk of data has arrived
            if current_count >= 394:
                print(f"\n--- Measurement captured successfully!")
                # Query only 394 readings from the buffer
                start_idx = 1
                end_idx = 394
                query_cmd = f"printbuffer({start_idx}, {end_idx}, defbuffer1.readings)\n"

                # Download chunk of data
                raw_data = self._cmd_send(query_cmd.encode('utf-8'), get_res=True)
                clean_values = self._parse_data(raw_data)
                return clean_values
            _time.sleep(0.1)  # Keeps network traffic light during the 60-second wait

    @_ensure_connection
    def reset_trigger(self):
        """Reset the trigger model to prepare for the next external event."""
        self._cmd_send(b"trigger.model.abort()\n")
        # Short pause to let hardware state settle
        _time.sleep(0.05)
        # Clear buffer and re-arm the trigger model for the next external event
        self._cmd_send(b"defbuffer1.clear()\n")
        _time.sleep(0.05)
        self._cmd_send(b"trigger.model.initiate()\n")

        _time.sleep(0.1)

    # --- private methods ---

    def _cmd_recv_until(self, terminator='\n'):
        """Read from socket until terminator is reached."""

        raw_data = ""
        while True:
            chunk = self._socket.recv(4096).decode('utf-8')
            raw_data += chunk
            #Only break if end of line
            if raw_data.endswith(terminator):
                break
        return raw_data

    def _parse_data(self, raw_data):
        clean_values = []
        for v in raw_data.split(","):
            clean_text = v.strip()
            if clean_text:
                try:
                    clean_values.append(float(clean_text))
                except ValueError:
                    print(f"Warning: Skipped unparseable segment: '{clean_text}'")
        print(clean_values)
        return _np.array(clean_values)

    def _cmd_send(self, cmd, get_res=False):
        if self._socket:
            self._socket.sendall(cmd)
            if get_res:
                res = self._cmd_recv_until()
                return res.strip()
        return None
