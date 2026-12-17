"""DVF devices."""

import numpy as _np
from mathphys.functions import get_namedtuple as _get_namedtuple
from mathphys.imgproc import (
    FitGaussianScipy as _FitGaussianScipy,
    Image2D_Fit as _Image2D_Fit
)

from .device import Device as _Device
from .device import _PVAccessor, _PVNames

class DVF(_Device):
    """Beam Visualization Device ("Dispositivo de Visualização de Feixe")."""

    class DEVICES:
        """Devices names."""

        CAX_A1 = "CAX:A:BASLER01"
        CAX_B1 = "CAX:B:BASLER01"
        EMA_A2 = "EMA:A:BASLER02"
        PNR_A2 = "PNR:A:BASLER02"
        BO = "BO-50U:DI-VLightCam"
        ALL = (CAX_A1, CAX_B1, EMA_A2, PNR_A2, BO)

    _default_timeout = 10  # [s]

    _dvfparam_fields = (
        "MAX_INTENSITY_NR_BITS",
        "ACQUISITION_TIME_MIN",         # [s]
        "ACQUISITION_TIME_DEFAULT",     # [s]
        "EXPOSURE_TIME_DEFAULT",        # [s]
        "IMAGE_SIZE_Y",                 # [pixel]
        "IMAGE_SIZE_X",                 # [pixel]
        "IMAGE_PIXEL_SIZE",             # [um]
        "OPTICS_MAGNIFICATION_FACTOR",  # source to image
    )

    _dev2params = {
        DEVICES.CAX_A1: _get_namedtuple(
            "DVFParameters",
            _dvfparam_fields,
            (16, 0.5, 0.5, 0.100, 2064, 3088, 2.4, 5.0),
        ),
        DEVICES.CAX_B1: _get_namedtuple(
            "DVFParameters",
            _dvfparam_fields,
            (16, 0.5, 0.5, 0.100, 2064, 3088, 2.4, 5.0),
        ),
        DEVICES.BO: _get_namedtuple(
            "DVFParameters",
            _dvfparam_fields,
            (8, 0.5, 0.5, 0.005, 1024, 1280, 4.8, 5.0),
        ),
    }

    PROPERTIES_DEFAULT = (
        "cam1:MaxSizeX_RBV",
        "cam1:MaxSizeY_RBV",
        "cam1:SizeX",
        "cam1:SizeX_RBV",
        "cam1:SizeY",
        "cam1:SizeY_RBV",
        "cam1:MinX",
        "cam1:MinX_RBV",
        "cam1:MinY",
        "cam1:MinY_RBV",
        "cam1:PortName_RBV",
        "cam1:ArrayCallbacks",
        "cam1:ArrayCallbacks_RBV",
        "cam1:AcquireTime",
        "cam1:AcquireTime_RBV",
        "cam1:AcquirePeriod",
        "cam1:AcquirePeriod_RBV",
        "cam1:Acquire",
        "cam1:Acquire_RBV",
        "cam1:ImageMode",
        "cam1:ImageMode_RBV",
        "cam1:Gain",
        "cam1:Gain_RBV",
        "cam1:GainAuto",
        "cam1:GainAuto_RBV",
        "cam1:PixelFormat",
        "cam1:PixelFormat_RBV",
        "cam1:GC_TemperatureAbs_RBV",
        "cam1:ARFrameFailures",
        "cam1:ARFramesCompleted",
        "image1:NDArrayPort",
        "image1:NDArrayPort_RBV",
        "image1:EnableCallbacks",
        "image1:EnableCallbacks_RBV",
        "image1:ArraySize0_RBV",
        "image1:ArraySize1_RBV",
        "image1:DataType_RBV",
        "image1:ArrayData",
        "ROI1:PortName_RBV",
        "ROI1:NDArrayPort",
        "ROI1:NDArrayPort_RBV",
        "ROI1:EnableCallbacks",
        "ROI1:EnableCallbacks_RBV",
        "ROI1:MinX",
        "ROI1:MinX_RBV",
        "ROI1:MinY",
        "ROI1:MinY_RBV",
        "ROI1:SizeX",
        "ROI1:SizeX_RBV",
        "ROI1:SizeY",
        "ROI1:SizeY_RBV",
        "ROI1:EnableX",
        "ROI1:EnableX_RBV",
        "ROI1:EnableY",
        "ROI1:EnableY_RBV",
        "ROI1:ArrayCallbacks",
        "ROI1:ArrayCallbacks_RBV",
        "Trans1:EnableCallbacks",
        "Trans1:EnableCallbacks_RBV",
    )

    _PROPTY_NAME_MAP = dict()

    def __init__(self, devname, props2init="all", **kwargs):
        """Init."""
        if devname not in DVF.DEVICES.ALL:
            raise NotImplementedError(devname)
        if devname == DVF.DEVICES.BO:
            self._devname = devname
            props = self.PROPERTIES_DEFAULT
            self.PROPERTIES_DEFAULT = [
                self._get_propty(prop) for prop in props
            ]
        super().__init__(devname, props2init=props2init, **kwargs)

    @property
    def parameters(self):
        """Return DVF parameters."""
        return DVF._dev2params[self.devname]

    @property
    def intensity_saturation_value(self):
        """Image intensity saturation value."""
        pixel_format_to_num_bits = {
            0: 8,   # Mono8
            1: 12,  # Mono12
            2: 12,  # Mono12Packed
        }
        data_type_to_num_bits = {
            0: 8,   # Int8
            1: 8,   # UInt8
            2: 16,  # Int16
            3: 16,  # Uint16
            4: 32,  # Int32
            5: 32,  # UInt32
            6: 64,  # Int64
            7: 64,  # UInt64
            8: 32,  # Float32
            9: 64,  # Float64
        }
        used_bits = pixel_format_to_num_bits[self.pixel_format]
        max_bits = data_type_to_num_bits[self.data_type]
        max_intensity = (1 << used_bits) - 1
        if used_bits <= max_bits:
            # Shift intensity to align with most-significant bits
            max_intensity <<= max_bits - used_bits
        elif used_bits > max_bits:
            # Clip to maximum value allowed by the data type
            max_intensity = (1 << max_bits) - 1
        return max_intensity

    @property
    def exposure_time(self):
        """Camera exposure time [s]."""
        return self["cam1:AcquireTime"]

    @exposure_time.setter
    def exposure_time(self, value):
        """Camera exposure time [s]."""
        value = max(value, 0)
        self["cam1:AcquireTime"] = value

    @property
    def acquisition_time(self):
        """Camera acquisition time [s]."""
        return self["cam1:AcquirePeriod"]

    @acquisition_time.setter
    def acquisition_time(self, value):
        """Camera acquisition time [s]."""
        params = self.parameters
        value = max(value, params.ACQUISITION_TIME_MIN)
        self["cam1:AcquirePeriod"] = value

    @property
    def acquisition_status(self):
        """Return IOC acquisition status."""
        return self["cam1:Acquire"]

    @property
    def cam_max_sizex(self):
        """Camera max second dimension size [pixel]."""
        return self["cam1:MaxSizeX_RBV"]

    @property
    def cam_max_sizey(self):
        """Camera max first dimension size [pixel]."""
        return self["cam1:MaxSizeY_RBV"]

    @property
    def cam_sizex(self):
        """Camera image X width [pixels]."""
        # NOTE: the same as cam_sizex
        return self["cam1:SizeX_RBV"]

    @cam_sizex.setter
    def cam_sizex(self, value):
        """Set camera image X width [pixel]."""
        # NOTE: acquisition has to be turned off and on for
        # this to take effect on ROI and image1 modules
        value = int(value)
        if 0 < self.cam_minx + value <= self.cam_max_sizex:
            self["cam1:SizeX"] = value
        else:
            raise ValueError("Invalid offsetx and width combination!")

    @property
    def cam_sizey(self):
        """Camera image Y height [pixels]."""
        # NOTE: the same as cam_sizey
        return self["cam1:SizeY_RBV"]

    @cam_sizey.setter
    def cam_sizey(self, value):
        """Set camera image Y height [pixel]."""
        # NOTE: acquisition has to be turned off and on for
        # this to take effect on ROI and image1 modules
        value = int(value)
        if 0 < self.cam_miny + value <= self.cam_max_sizey:
            self["cam1:SizeY"] = value
        else:
            raise ValueError("Invalid offsety and height combination!")

    @property
    def cam_minx(self):
        """Camera image X offset [pixels]."""
        return self["cam1:MinX_RBV"]

    @cam_minx.setter
    def cam_minx(self, value):
        """Set camera image X offset [pixel]."""
        value = int(value)
        if 0 < value + self.cam_sizex <= self.cam_max_sizex:
            self["cam1:MinX"] = value
        else:
            raise ValueError("Invalid offsetx and width combination!")

    @property
    def cam_miny(self):
        """Camera image Y offset [pixels]."""
        return self["cam1:MinY_RBV"]

    @cam_miny.setter
    def cam_miny(self, value):
        """Set camera image Y offset [pixel]."""
        value = int(value)
        if 0 <= value + self.cam_sizey <= self.cam_max_sizey:
            self["cam1:MinY"] = value
        else:
            raise ValueError("Invalid offsety and height combination!")

    @property
    def cam_roi(self):
        """Return current ROI (offsetx, offsety, width, height)."""
        roi = (self.cam_minx, self.cam_miny, self.cam_sizex, self.cam_sizey)
        return roi

    @property
    def roi_minx(self):
        """."""
        return self["ROI1:MinX_RBV"]

    @roi_minx.setter
    def roi_minx(self, value):
        """."""
        self["ROI1:MinX"] = int(value)

    @property
    def roi_miny(self):
        """."""
        return self["ROI1:MinY_RBV"]

    @roi_miny.setter
    def roi_miny(self, value):
        """."""
        self["ROI1:MinY"] = int(value)

    @property
    def image_sizex(self):
        """Image second dimension size [pixel]."""
        return self["image1:ArraySize0_RBV"]

    @property
    def image_sizey(self):
        """Image first dimension size [pixel]."""
        return self["image1:ArraySize1_RBV"]

    @property
    def image(self):
        """Return DVF image formatted as a (sizey, sizex) numpy matrix."""
        shape = (self.image_sizey, self.image_sizex)
        data = self["image1:ArrayData"]
        image = _np.reshape(data, shape)
        return image

    @property
    def image_auto_monitor(self):
        """Image PV auto monitor."""
        propty = self._get_propty("image1:ArrayData")
        return self.pv_object(propty).auto_monitor

    @image_auto_monitor.setter
    def image_auto_monitor(self, value):
        """Set image PV auto monitor."""
        propty = self._get_propty("image1:ArrayData")
        self.pv_object(propty).auto_monitor = bool(value)

    @property
    def image_pixel_size(self):
        """Image pixel size [um]."""
        params = self.parameters
        return params.IMAGE_PIXEL_SIZE

    @property
    def optics_magnification_factor(self):
        """Source to image magnification factor."""
        params = self.parameters
        return params.OPTICS_MAGNIFICATION_FACTOR

    @property
    def conv_pixel_2_srcsize(self):
        """Pixel to source size convertion factor."""
        pixel_size = self.image_pixel_size
        mag_factor = self.optics_magnefication_factor
        pixel2srcsize = pixel_size / mag_factor
        return pixel2srcsize

    @property
    def gain(self):
        """Return camera gain."""
        return self["cam1:Gain_RBV"]

    @gain.setter
    def gain(self, value):
        """Set camera gain."""
        self["cam1:Gain"] = value

    @property
    def gain_auto(self):
        """Return camera gain auto."""
        return self["cam1:GainAuto_RBV"]

    @gain_auto.setter
    def gain_auto(self, value):
        """Set camera gain auto."""
        self["cam1:GainAuto"] = value

    @property
    def pixel_format(self):
        """Return camera pixel format."""
        return self["cam1:PixelFormat_RBV"]

    @pixel_format.setter
    def pixel_format(self, value):
        """Set camera pixel format."""
        self["cam1:PixelFormat"] = value

    @property
    def data_type(self):
        """Return image data type."""
        return self["image1:DataType_RBV"]

    @property
    def cam_temperature(self):
        """Return camera temperature."""
        return self["cam1:GC_TemperatureAbs_RBV"]

    @property
    def cam_frames_completed(self):
        """Return number of acquisition frames completed."""
        return self["cam1:ARFramesCompleted"]

    @property
    def cam_frames_failures(self):
        """Return number of acquisition frames failures."""
        return self["cam1:ARFrameFailures"]

    # def _set_motors_ctrl(self):

    def cmd_reset(self, timeout=None):
        """Reset DVF to a standard configuration."""
        props_values = {
            "cam1:ArrayCallbacks": 1,  # Enable passing array
            "cam1:ImageMode": 2,  # Continuous
            "cam1:PixelFormat": 1,  # Mono12
            # ROI1 takes images from camera driver
            "ROI1:NDArrayPort": self["cam1:PortName_RBV"],
            "ROI1:EnableCallbacks": 1,  # Enable getting from NDArrayPort
            "ROI1:MinX": 0,  # [pixel]
            "ROI1:MinY": 0,  # [pixel]
            "ROI1:SizeX": self.cam_max_sizex,  # [pixel]
            "ROI1:SizeY": self.cam_max_sizey,  # [pixel]
            "ROI1:EnableX": 1,  # Enable
            "ROI1:EnableY": 1,  # Enable
            "ROI1:ArrayCallbacks": 1,  # Enable passing array
            # image1 takes images from ROI1
            "image1:NDArrayPort": self["ROI1:PortName_RBV"],
            "image1:EnableCallbacks": 1,  # Enable
            "Trans1:EnableCallbacks": 0,  # Disable
        }

        # set properties
        for propty, value in props_values.items():
            self[propty] = value

        # check readback values
        for propty, value in props_values.items():
            propty = self._get_propty(propty)
            if not self.wait(propty + '_RBV', value, timeout=timeout):
                return False

        # configure image acquisition parameters
        params = self.parameters
        self.exposure_time = params.EXPOSURE_TIME_DEFAULT
        self.acquisition_time = params.ACQUISITION_TIME_DEFAULT
        return True

    def cmd_acquire_on(self, timeout=_default_timeout):
        """Tune IOC image acquisition on."""
        return self._set_and_wait("cam1:Acquire", 1, timeout=timeout)

    def cmd_acquire_off(self, timeout=_default_timeout):
        """Tune IOC image acquisition off."""
        return self._set_and_wait("cam1:Acquire", 0, timeout=timeout)

    def cmd_cam_roi_set(self, offsetx, offsety, width, height, timeout=None):
        """Set cam image ROI and reset aquisition."""
        c_width, c_height = self.cam_sizex, self.cam_sizey
        n_width, n_height = int(width), int(height)

        if not self.cmd_acquire_off(timeout=timeout):
            return False
        if n_width < c_width:
            self._set_and_wait("cam1:SizeX", width, timeout=timeout)
            self._set_and_wait("cam1:MinX", offsetx, timeout=timeout)
        else:
            self._set_and_wait("cam1:MinX", offsetx, timeout=timeout)
            self._set_and_wait("cam1:SizeX", width, timeout=timeout)
        if n_height < c_height:
            self._set_and_wait("cam1:SizeY", height, timeout=timeout)
            self._set_and_wait("cam1:MinY", offsety, timeout=timeout)
        else:
            self._set_and_wait("cam1:MinY", offsety, timeout=timeout)
            self._set_and_wait("cam1:SizeY", height, timeout=timeout)
        if not self.cmd_acquire_on(timeout=timeout):
            return False

        return True

    def cmd_cam_roi_reset(self, timeout=None):
        """."""
        return self.cmd_cam_roi_set(
            offsetx=0,
            offsety=0,
            width=self.cam_max_sizex,
            height=self.cam_max_sizey,
            timeout=timeout,
        )

    def _get_propty(self, propty):
        if self.devname != DVF.DEVICES.BO:
            return propty

        if DVF.DEVICES.BO not in DVF._PROPTY_NAME_MAP:
            DVF._PROPTY_NAME_MAP[DVF.DEVICES.BO] = dict()
        propty_name_map = DVF._PROPTY_NAME_MAP[DVF.DEVICES.BO]
        if propty not in propty_name_map:
            if ":" in propty:
                plug, prop = propty.split(":")
                plug = plug.replace("cam", "Cam")
                plug = plug.replace("image", "Image")
                plug = plug.replace("Trans", "Transf")
                plug = plug.replace("ARFrameFailures", "FAILURES_RBV")
                plug = plug.replace("ARFramesCompleted", "COMPLETED_RBV")
                plug = plug.replace("GC_TemperatureAbs_RBV", "Temp-Mon")
                propty = plug + prop
            propty_name_map[propty] = propty
        return propty_name_map[propty]

    def __getitem__(self, propty):
        """Return value of property."""
        propty = self._get_propty(propty)
        return super().__getitem__(propty)

    def __setitem__(self, propty, value):
        """Set value of property."""
        propty = self._get_propty(propty)
        return super().__setitem__(propty, value)

    @staticmethod
    def conv_devname2parameters(devname):
        """."""
        return DVF._dev2params[devname]

    def _set_and_wait(self, propty, value, timeout=None):
        """."""
        timeout = timeout or self._default_timeout
        self[propty] = value
        propty = self._get_propty(propty)
        return self.wait(propty + '_RBV', value, timeout=timeout)


class DVFImgProc(DVF):
    """."""

    class DEVICES:
        """."""

        CAX_B1 = "CAX:B:BASLER01"

        ALL = (CAX_B1,)

    _DEFAULT_MOTOR_TIMEOUT = 2.0  # [s]

    PROPERTIES_DEFAULT = DVF.PROPERTIES_DEFAULT + (
        "ImgIntensityMax-Mon",
        "ImgIntensityMin-Mon",
        "ImgIntensitySum-Mon",
        "ImgIsSaturated-Mon",
        "ImgIsWithBeam-Mon",
        "ImgIsWithBeamThreshold-SP",
        "ImgIsWithBeamThreshold-RB",
        "ImgROIX-RB",
        "ImgROIX-SP",
        "ImgROIXCenter-Mon",
        "ImgROIXFWHM-Mon",
        "ImgROIY-RB",
        "ImgROIY-SP",
        "ImgROIYCenter-Mon",
        "ImgROIYFWHM-Mon",
        "ImgLog-Mon",
        "ImgROIUpdateWithFWHM-Sel",
        "ImgROIUpdateWithFWHM-Sts",
        "ImgROIYUpdateWithFWHMFactor-RB",
        "ImgROIYUpdateWithFWHMFactor-SP",
        "ImgROIXUpdateWithFWHMFactor-RB",
        "ImgROIXUpdateWithFWHMFactor-SP",
        "ImgROIXFitMean-Mon",
        "ImgROIXFitSigma-Mon",
        "ImgROIXFitAmplitude-Mon",
        "ImgROIXFitError-Mon",
        "ImgROIYFitMean-Mon",
        "ImgROIYFitSigma-Mon",
        "ImgROIYFitAmplitude-Mon",
        "ImgROIYFitError-Mon",
        "ImgFitAngle-Mon",
        "ImgFitSigma1-Mon",
        "ImgFitSigma2-Mon",
        "ImgFitProcTime-Mon",
        "ImgFitAngleUseCMomSVD-Sel",
        "ImgFitAngleUseCMomSVD-Sts",
        "ImgDVFStatus-Mon",
        "ImgDVFStatusLabels-Cte",
    )

    def __init__(self, devname, props2init="all", **kwargs):
        """."""
        super().__init__(devname=devname, props2init=props2init, **kwargs)
        self._fitgaussian = _FitGaussianScipy()

    @property
    def intensity_min(self):
        """Image min intensity."""
        return self["ImgIntensityMin-Mon"]

    @property
    def intensity_max(self):
        """Image max intensity."""
        return self["ImgIntensityMax-Mon"]

    @property
    def intensity_sum(self):
        """Image sum intensity."""
        return self["ImgIntensitySum-Mon"]

    @property
    def is_saturated(self):
        """Whether image is saturated."""
        return self["ImgIsSaturated-Mon"]

    @property
    def is_with_beam(self):
        """Whether image is with beam."""
        return self["ImgIsWithBeam-Mon"]

    @property
    def is_with_beam_threashold(self):
        """Get image is with beam threashold."""
        return self["ImgIsWithBeamThreshold-RB"]

    @is_with_beam_threashold.setter
    def is_with_beam_threashold(self, value):
        """Set image is with beam threashold."""
        self["ImgIsWithBeamThreshold-SP"] = value

    @property
    def roiy(self):
        """."""
        return self["ImgROIY-RB"]

    @roiy.setter
    def roiy(self, value):
        """."""
        self["ImgROIY-SP"] = value

    @property
    def roix(self):
        """."""
        return self["ImgROIX-RB"]

    @roix.setter
    def roix(self, value):
        """."""
        self["ImgROIX-SP"] = value

    @property
    def roiy_center(self):
        """."""
        return self["ImgROIYCenter-Mon"]

    @property
    def roix_center(self):
        """."""
        return self["ImgROIXCenter-Mon"]

    @property
    def roiy_fwhm(self):
        """."""
        return self["ImgROIYFWHM-Mon"]

    @property
    def roix_fwhm(self):
        """."""
        return self["ImgROIXFWHM-Mon"]

    @property
    def roiy_fit_amplitude(self):
        """."""
        return self["ImgROIYFitAmplitude-Mon"]

    @property
    def roix_fit_amplitude(self):
        """."""
        return self["ImgROIXFitAmplitude-Mon"]

    @property
    def roiy_fit_mean(self):
        """."""
        return self["ImgROIYFitMean-Mon"]

    @property
    def roix_fit_mean(self):
        """."""
        return self["ImgROIXFitMean-Mon"]

    @property
    def roiy_fit_sigma(self):
        """."""
        return self["ImgROIYFitSigma-Mon"]

    @property
    def roix_fit_sigma(self):
        """."""
        return self["ImgROIXFitSigma-Mon"]

    @property
    def roiy_fit_error(self):
        """."""
        return self["ImgROIYFitError-Mon"]

    @property
    def roix_fit_error(self):
        """."""
        return self["ImgROIXFitError-Mon"]

    @property
    def roiy_fwhm_factor(self):
        """."""
        return self["ImgROIYUpdateWithFWHMFactor-RB"]

    @roiy_fwhm_factor.setter
    def roiy_fwhm_factor(self, value):
        """."""
        self["ImgROIYUpdateWithFWHMFactor-SP"] = value

    @property
    def roix_fwhm_factor(self):
        """."""
        return self["ImgROIXUpdateWithFWHMFactor-RB"]

    @roix_fwhm_factor.setter
    def roix_fwhm_factor(self, value):
        """."""
        self["ImgROIXUpdateWithFWHMFactor-SP"] = value

    @property
    def roi_update_with_fwhm(self):
        """."""
        return bool(self["ImgROIUpdateWithFWHM-Sts"])

    @roi_update_with_fwhm.setter
    def roi_update_with_fwhm(self, value):
        """."""
        self["ImgROIUpdateWithFWHM-Sel"] = bool(value)

    @property
    def fit_angle(self):
        """."""
        return self["ImgFitAngle-Mon"]

    @property
    def fit_sigma1(self):
        """."""
        return self["ImgFitSigma1-Mon"]

    @property
    def fit_sigma2(self):
        """."""
        return self["ImgFitSigma2-Mon"]

    @property
    def fit_proctime(self):
        """Return image processing time [ms]."""
        return self["ImgFitProcTime-Mon"]

    @property
    def fit_angle_use_cmom_svd(self):
        """."""
        return self["ImgFitAngleUseCMomSVD-Sts"]

    @fit_angle_use_cmom_svd.setter
    def fit_angle_use_cmom_svd(self, value):
        """."""
        self["ImgFitAngleUseCMomSVD-Sel"] = bool(value)

    @property
    def log(self):
        """."""
        return self["ImgLog-Mon"]

    def cam_roi_calc(self, roix_fwhm_factor, roiy_fwhm_factor):
        """Return ROI based on FWHM factors."""
        multp = 4

        width = 2 * self.roix_fwhm * abs(roix_fwhm_factor)
        width = int(width)
        width -= width % multp
        centerx = self.cam_minx + self.roix_center
        offsetx = int(centerx - width / 2)
        offsetx -= offsetx % multp

        height = 2 * self.roiy_fwhm * abs(roiy_fwhm_factor)
        height = int(height)
        height -= height % multp
        centery = self.cam_miny + self.roiy_center
        offsety = int(centery - height / 2)
        offsety -= offsety % multp

        params = (offsetx, offsety, width, height)

        # check parameters, return False if inconsistent
        if width <= 0 or width > self.cam_max_sizex:
            return False, params
        if height <= 0 or height > self.cam_max_sizey:
            return False, params
        if offsetx < 0 or offsetx + width >= self.cam_max_sizex:
            return False, params
        if offsety < 0 or offsety + height >= self.cam_max_sizey:
            return False, params

        # all ok, return parameters with True status.
        return True, params

    def create_image2dfit(self):
        """Return a Image2DFit object with current image as data."""
        imgfit2d = _Image2D_Fit(
            data=self.image,
            fitgauss=self._fitgaussian,
            roix=self.roix,
            roiy=self.roiy,
        )
        return imgfit2d


class CAXDtc(DVFImgProc, _PVAccessor):
    """CARCARÁ detector (DVF with motor controls)."""

    _THRESHOLD_POS = 0.01  # [mm] -- PLACEHOLDER

    class DEVICES:
        """."""

        CAX_B1 = "CAX:B"

        ALL = (CAX_B1,)

    # --- PVS ---
    PVS = _PVNames()

    def __init__(self, devname=None, props2init="all"):
        """Init."""
        if devname is None:
            devname = self.DEVICES.CAX_B1
        if devname not in self.DEVICES.ALL:
            raise ValueError("Wrong value for devname")

        super().__init__(devname=devname + ":BASLER01", props2init=props2init)
        self._motor_devname = devname
        self.PROPERTIES_DEFAULT += (
            "PP01:E.VAL",
            "PP01:E.RBV",
            "PP01:E.STOP",
            "PP01:E.LLM",
            "PP01:E.HLM",
            "PP01:F.VAL",
            "PP01:F.RBV",
            "PP01:F.STOP",
        )

        pvprefix = 'PP01:'

        # DVF z translation
        self.PVS.Z         = pvprefix + "E"          # Motor base name -> points to sp value
        self.PVS.Z_SP      = pvprefix + "E.VAL"      # Setpoint value
        self.PVS.Z_MON     = pvprefix + "E.RBV"      # Readback value
        self.PVS.Z_HILM    = pvprefix + "E.HLM"      # High limit
        self.PVS.Z_LOLM    = pvprefix + "E.LLM"      # Low limit
        self.PVS.Z_ENBL    = pvprefix + "E.CNEN"     # Enable/Disable
        self.PVS.Z_DMVN    = pvprefix + "E.DMOV"    # Done moving
        self.PVS.Z_MVN     = pvprefix + "E.MOVN"     # Motor is moving
        self.PVS.Z_STOP    = pvprefix + "E.STOP"     # Stop command
        self.PVS.Z_DESC    = pvprefix + "E.DESC"     # Description

        # DVF lens focus control
        self.PVS.LENS      = pvprefix + "F"          # Motor base name -> points to sp value
        self.PVS.LENS_SP   = pvprefix + "F.VAL"      # Setpoint value
        self.PVS.LENS_MON  = pvprefix + "F.RBV"      # Readback value
        self.PVS.LENS_HILM = pvprefix + "F.HLM"      # High limit
        self.PVS.LENS_LOLM = pvprefix + "F.LLM"      # Low limit
        self.PVS.LENS_ENBL = pvprefix + "F.CNEN"     # Enable/Disable
        self.PVS.LENS_DMVN = pvprefix + "F.DMOV"    # Done moving
        self.PVS.LENS_MVN  = pvprefix + "F.MOVN"     # Motor is moving
        self.PVS.LENS_STOP = pvprefix + "F.STOP"     # Stop command
        self.PVS.LENS_DESC = pvprefix + "F.DESC"     # Description

        # Create PROPERTIES_DEFAULT from PVS
        self.PROPERTIES_DEFAULT = DVFImgProc.PROPERTIES_DEFAULT + tuple(
            set(vars(self.PVS).values())
        )

    def _get_pvname(self, propty):
        """Override to handle motor PVs that live under base devname.

        (not BASLER01). Overrides siriuspy.devices.Device._get_pvaname
        """
        # Motor PVs don't have BASLER01 in their path
        if "PP01" in propty:
            return self._motor_devname + ":" + propty
        # All other PVs follow normal pattern
        return super()._get_pvname(propty)
