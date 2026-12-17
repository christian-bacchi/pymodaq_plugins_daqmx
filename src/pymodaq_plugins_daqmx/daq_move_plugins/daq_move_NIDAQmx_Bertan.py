"""Generic actuator for one analog output of an NI device: a level in volts or amperes, set on demand.

There is no clock and no waveform (for voltage ramps, see ``DAQ_Move_NIDAQmx_RampOutput``; for a digital line,
``DAQ_Move_NIDAQmx_DO``). The common behaviour (zero at start, change and close, position = last level written) is in
``OutputActuator``.
"""
import numpy as np
from pymodaq.control_modules.daq_move_ui.utils import UiType
from pymodaq.control_modules.move_utility_classes import comon_parameters_fun, main
from pymodaq.utils.daq_utils import ThreadCommand

from pymodaq_plugins_daqmx.hardware.national_instruments.api import (AnalogOutputTask, AOCurrent, AOVoltage,
                                                                      ChannelKind, TaskConfig)
from pymodaq_plugins_daqmx.hardware.national_instruments.output_actuator import OutputActuator

from types import SimpleNamespace

ANALOG_TYPES = {'voltage': (AOVoltage, 'V'), 'current': (AOCurrent, 'A')}  # type -> channel of the API, unit

class FakeController:
    """Simulated NI controller for testing the voltage conversion."""

    def __init__(self):
        self.last_voltage = None

    def write_analog(self, voltage):
        self.last_voltage = voltage
        print(f"Simulated AO voltage: {voltage:.3f} V")

    def close(self):
        pass

class DAQ_Move_NIDAQmx_Bertan(OutputActuator):
    """One analog output: the level in V or A, cut to the range of the output."""
    _controller_units = 'V'
    _epsilons = [1e-3]
    ui_type = UiType.SIMPLE  # a value to type and a button to set it
    output_kind = ChannelKind.AO
    rebuild_on = ('channel', 'type', 'ao_min', 'ao_max')
    params = [
        {'title': 'Output:', 'name': 'channel', 'type': 'list', 'limits': [], 'tip': 'An analog output (Dev1/ao0)'},
        {'title': 'V min:', 'name': 'hv_min', 'type': 'float', 'value': 0., 'suffix': 'V',
         'tip': 'Lowest level of the output; the level asked is cut to the range'},
        {'title': 'V max:', 'name': 'hv_max', 'type': 'float', 'value': 12000., 'suffix': 'V'},
        {'title': 'AO min:', 'name': 'ao_min', 'type': 'float', 'value': 0., 'suffix': 'V'},
        {'title': 'AO max:', 'name': 'ao_max', 'type': 'float', 'value': 5., 'suffix': 'V'},
        {'title': 'Conversion Factor:', 'name': 'conv_factor', 'type': 'float', 'value': 4000.},
    ] + comon_parameters_fun(False, axis_names=OutputActuator._axis_names, epsilon=_epsilons)

    def make_task(self):
        cls = ANALOG_TYPES['voltage'][0]
        return AnalogOutputTask(TaskConfig(channels=[cls(self.settings['channel'], self.settings['ao_min'],
                                                         self.settings['ao_max'])]))

    def send(self, level: float) -> None:
        self.check_parameters()

        ao_voltage = float(level) / self.settings['conv_factor']

        if not self.settings['ao_min'] <= ao_voltage <= self.settings['ao_max']:
            raise ValueError("Requested analog voltage is outside the NI output range.")

        self.controller.write_analog(ao_voltage)
        self.level = float(level)

    def show_settings(self) -> None:
        self.settings.child('hv_min').setOpts(suffix='V')
        self.settings.child('hv_max').setOpts(suffix='V')
        self.axis_unit = 'V'

    def check_parameters(self):
        """Check the consistency of the Bertan and NI output settings."""

        hv_min = float(self.settings['hv_min'])
        hv_max = float(self.settings['hv_max'])
        ao_min = float(self.settings['ao_min'])
        ao_max = float(self.settings['ao_max'])
        conv_factor = float(self.settings['conv_factor'])

        if hv_min > hv_max:
            raise ValueError("V min must be lower than or equal to V max.")

        if conv_factor <= 0:
            raise ValueError("Conversion factor must be strictly positive.")

        if ao_min > ao_max:
            raise ValueError("AO min must be lower than or equal to AO max.")

        # Check that the Bertan voltage range fits within the NI output range
        required_ao_min = hv_min / conv_factor
        required_ao_max = hv_max / conv_factor

        if required_ao_min < ao_min or required_ao_max > ao_max:
            raise ValueError(
                "The Bertan voltage range exceeds the configured NI analog output range."
            )

    def clip(self, level: float) -> float:
        clipped = float(np.clip(level, self.settings['hv_min'], self.settings['hv_max']))
        if clipped != level:
            self.emit_status(ThreadCommand('outofbounds'))
        return clipped

def test_conversion():
    """Test voltage conversion and limits without NI hardware."""

    fake = FakeController()

    test_context = SimpleNamespace(
        settings={
            'conv_factor': 4000.0,
            'hv_min': 0.0,
            'hv_max': 12000.0,
            'ao_min': 0.0,
            'ao_max': 5.0
        },
        controller=fake,
        level=0.0,
        emit_status=lambda command: print("Out of bounds!"),
        check_parameters=lambda: DAQ_Move_NIDAQmx_Bertan.check_parameters(test_context)
    )

    test_values = [-1000, 5000, 12000, 15000]

    for hv_voltage in test_values:
        # Check parameter consistency
        DAQ_Move_NIDAQmx_Bertan.check_parameters(test_context)

        # Apply the Bertan voltage limits
        clipped_voltage = DAQ_Move_NIDAQmx_Bertan.clip(
            test_context, hv_voltage
        )

        # Convert the limited voltage into NI analog voltage
        DAQ_Move_NIDAQmx_Bertan.send(
            test_context, clipped_voltage
        )

        expected_voltage = clipped_voltage / test_context.settings['conv_factor']

        assert fake.last_voltage == expected_voltage
        assert test_context.level == clipped_voltage

    print("All conversion and limit tests passed!")

if __name__ == '__main__':
    main(__file__)
