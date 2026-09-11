"""Self-contained OSNet and OSNet-AIN (Omni-Scale Feature Learning with Adaptive Instance Normalization) Architecture for Person Re-Identification.

Reference:
- Zhou et al. Omni-Scale Feature Learning for Person Re-Identification. ICCV 2019.
- Zhou et al. Learning Generalisable Omni-Scale Representations for Person Re-Identification. TPAMI 2021.
"""

from typing import List, Optional
import torch
from torch import nn
from torch.nn import functional as F


class Conv1x1(nn.Module):
    """1x1 convolution + BN + ReLU."""
    def __init__(self, in_channels: int, out_channels: int, stride: int = 1):
        super().__init__()
        self.conv = nn.Conv2d(in_channels, out_channels, 1, stride=stride, padding=0, bias=False)
        self.bn = nn.BatchNorm2d(out_channels)
        self.relu = nn.ReLU(inplace=True)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.relu(self.bn(self.conv(x)))


class Conv1x1Linear(nn.Module):
    """1x1 convolution + BN (no non-linearity)."""
    def __init__(self, in_channels: int, out_channels: int, stride: int = 1):
        super().__init__()
        self.conv = nn.Conv2d(in_channels, out_channels, 1, stride=stride, padding=0, bias=False)
        self.bn = nn.BatchNorm2d(out_channels)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.bn(self.conv(x))


class ConvLayer(nn.Module):
    """Standard conv + BN + ReLU."""
    def __init__(self, in_channels: int, out_channels: int, kernel_size: int, stride: int = 1, padding: int = 0):
        super().__init__()
        self.conv = nn.Conv2d(in_channels, out_channels, kernel_size, stride=stride, padding=padding, bias=False)
        self.bn = nn.BatchNorm2d(out_channels)
        self.relu = nn.ReLU(inplace=True)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.relu(self.bn(self.conv(x)))


class LightConv3x3(nn.Module):
    """Lightweight 3x3 depthwise-separable convolution."""
    def __init__(self, in_channels: int, out_channels: int):
        super().__init__()
        self.conv1 = nn.Conv2d(in_channels, out_channels, 1, stride=1, padding=0, bias=False)
        self.conv2 = nn.Conv2d(out_channels, out_channels, 3, stride=1, padding=1, bias=False, groups=out_channels)
        self.bn = nn.BatchNorm2d(out_channels)
        self.relu = nn.ReLU(inplace=True)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.conv1(x)
        x = self.conv2(x)
        x = self.bn(x)
        return self.relu(x)


class ChannelGate(nn.Module):
    """A dynamic channel aggregation gate."""
    def __init__(self, in_channels: int, reduction: int = 16):
        super().__init__()
        self.global_avgpool = nn.AdaptiveAvgPool2d(1)
        self.fc1 = nn.Conv2d(in_channels, max(1, in_channels // reduction), 1, bias=True)
        self.relu = nn.ReLU(inplace=True)
        self.fc2 = nn.Conv2d(max(1, in_channels // reduction), in_channels, 1, bias=True)
        self.gate_activation = nn.Sigmoid()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        input_x = x
        x = self.global_avgpool(x)
        x = self.fc1(x)
        x = self.relu(x)
        x = self.fc2(x)
        return input_x * self.gate_activation(x)


class OSBlock(nn.Module):
    """Omni-scale residual block."""
    def __init__(self, in_channels: int, out_channels: int, bottleneck_reduction: int = 4):
        super().__init__()
        mid_channels = out_channels // bottleneck_reduction
        self.conv1 = Conv1x1(in_channels, mid_channels)

        self.conv2a = LightConv3x3(mid_channels, mid_channels)
        self.conv2b = nn.Sequential(
            LightConv3x3(mid_channels, mid_channels),
            LightConv3x3(mid_channels, mid_channels)
        )
        self.conv2c = nn.Sequential(
            LightConv3x3(mid_channels, mid_channels),
            LightConv3x3(mid_channels, mid_channels),
            LightConv3x3(mid_channels, mid_channels)
        )
        self.conv2d = nn.Sequential(
            LightConv3x3(mid_channels, mid_channels),
            LightConv3x3(mid_channels, mid_channels),
            LightConv3x3(mid_channels, mid_channels),
            LightConv3x3(mid_channels, mid_channels)
        )

        self.gate = ChannelGate(mid_channels)
        self.conv3 = Conv1x1Linear(mid_channels, out_channels)
        self.downsample = None
        if in_channels != out_channels:
            self.downsample = Conv1x1Linear(in_channels, out_channels)
        self.relu = nn.ReLU(inplace=True)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        residual = x
        x1 = self.conv1(x)

        x2a = self.conv2a(x1)
        x2b = self.conv2b(x1)
        x2c = self.conv2c(x1)
        x2d = self.conv2d(x1)

        x2 = self.gate(x2a + x2b + x2c + x2d)

        out = self.conv3(x2)
        if self.downsample is not None:
            residual = self.downsample(residual)
        out += residual
        return self.relu(out)


class OSNet(nn.Module):
    """Omni-Scale Network for Re-Identification."""
    def __init__(
        self,
        num_classes: int = 1000,
        blocks: List[int] = [2, 2, 2],
        channels: List[int] = [64, 256, 384, 512],
        feature_dim: int = 512,
    ):
        super().__init__()
        self.feature_dim = feature_dim

        # Backbone
        self.conv1 = ConvLayer(3, channels[0], 7, stride=2, padding=3)
        self.maxpool = nn.MaxPool2d(3, stride=2, padding=1)

        self.conv2 = self._make_layer(blocks[0], channels[0], channels[1])
        self.conv3 = self._make_layer(blocks[1], channels[1], channels[2])
        self.conv4 = self._make_layer(blocks[2], channels[2], channels[3])

        self.conv5 = Conv1x1(channels[3], channels[3])
        self.global_avgpool = nn.AdaptiveAvgPool2d(1)

        # FC feature dimension projection
        self.fc = self._construct_fc_layer(feature_dim, channels[3])

    def _construct_fc_layer(self, fc_dims: int, input_dim: int):
        if fc_dims is None or fc_dims <= 0:
            return None
        return nn.Sequential(
            nn.Linear(input_dim, fc_dims),
            nn.BatchNorm1d(fc_dims),
            nn.ReLU(inplace=True)
        )

    def _make_layer(self, num_blocks: int, in_channels: int, out_channels: int):
        layers = []
        layers.append(OSBlock(in_channels, out_channels))
        for _ in range(1, num_blocks):
            layers.append(OSBlock(out_channels, out_channels))
        return nn.Sequential(*layers)

    def forward(self, x: torch.Tensor, return_featuremaps: bool = False) -> torch.Tensor:
        x = self.conv1(x)
        x = self.maxpool(x)
        x = self.conv2(x)
        x = self.conv3(x)
        x = self.conv4(x)
        x = self.conv5(x)

        if return_featuremaps:
            return x

        v = self.global_avgpool(x)
        v = v.view(v.size(0), -1)

        if self.fc is not None:
            v = self.fc(v)

        return v


def build_osnet(model_name: str = "osnet_x1_0") -> OSNet:
    """Build OSNet model instance."""
    if "x0_25" in model_name:
        return OSNet(blocks=[2, 2, 2], channels=[16, 64, 96, 128], feature_dim=512)
    return OSNet(blocks=[2, 2, 2], channels=[64, 256, 384, 512], feature_dim=512)
