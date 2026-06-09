import { Box, SxProps, Theme } from "@mui/material";
import React from "react";
import GameIconsAxolotl from "./icons/GameIconsAxolotl";

interface LogoProps {
 variant?: "full" | "icon";
 width?: number | string;
 height?: number | string;
 sx?: SxProps<Theme>;
}

/**
 * CURSA Logo Component
 *
 * Displays the axolotl logo.
 * Supports full and icon sizes.
 */
const Logo: React.FC<LogoProps> = ({ variant = "full", width, height, sx = {} }) => {
 const defaultWidth = variant === "full" ? 360 : 120;
 const defaultHeight = variant === "full" ? 480 : 120;

 return (
  <Box
     component={GameIconsAxolotl}
     aria-label="CURSA"
   sx={{
    width: width ?? defaultWidth,
    height: height ?? defaultHeight,
    objectFit: "contain",
    userSelect: "none",
    ...sx,
   }}
  />
 );
};

export default Logo;
