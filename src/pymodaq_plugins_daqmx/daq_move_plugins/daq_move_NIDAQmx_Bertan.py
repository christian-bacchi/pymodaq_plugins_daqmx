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

ANALOG_TYPES = {'voltage': (AOVoltage, 'V'), 'current': (AOCurrent, 'A')}  # type -> channel of the API, unit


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
        ao_voltage = float(level)/ self.settings['conv_factor']
        self.controller.write_analog(ao_voltage)
        self.level = float(level)

    def show_settings(self) -> None:
        self.settings.child('hv_min').setOpts(suffix='V')
        self.settings.child('hv_max').setOpts(suffix='V')
        self.axis_unit = 'V'

    def clip(self, level: float) -> float:
        clipped = float(np.clip(level, self.settings['hv_min'], self.settings['hv_max']))
        if clipped != level:
            self.emit_status(ThreadCommand('outofbounds'))
        return clipped


if __name__ == '__main__':
    main(__file__)
