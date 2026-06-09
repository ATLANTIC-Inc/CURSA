import * as React from "react";
import { useCallback, useState, type ComponentType, type SVGProps } from "react";
import { Link } from "react-router-dom";

import {
    SidebarGroup,
    SidebarGroupContent,
    SidebarMenu,
    SidebarMenuButton,
    SidebarMenuItem,
} from "./ui/sidebar";

export function NavSecondary({
 items,
 ...props
}: {
 items: {
  title: string;
  url: string;
    icon: ComponentType<SVGProps<SVGSVGElement>>;
 }[];
} & React.ComponentPropsWithoutRef<typeof SidebarGroup>) {
 const [hoveredNavItemTitle, setHoveredNavItemTitle] = useState<string | null>(null);
 const [navIconNonces, setNavIconNonces] = useState<Record<string, number>>({});

 const replayNavIconAnimation = useCallback((title: string) => {
    setHoveredNavItemTitle(title);
    setNavIconNonces((previous) => ({
     ...previous,
     [title]: (previous[title] ?? 0) + 1,
    }));
 }, []);

 const stopNavIconAnimation = useCallback((title: string) => {
    setHoveredNavItemTitle((previous) => (previous === title ? null : previous));
 }, []);

 const animatedIconTitles = new Set(["Аккаунт", "Настройки"]);

 return (
  <SidebarGroup {...props}>
   <SidebarGroupContent>
    <SidebarMenu>
     {items.map((item) => (
      <SidebarMenuItem key={item.title}>
       <SidebarMenuButton asChild>
        <Link
         to={item.url}
         onMouseEnter={() => replayNavIconAnimation(item.title)}
         onFocus={() => replayNavIconAnimation(item.title)}
         onMouseLeave={() => stopNavIconAnimation(item.title)}
         onBlur={() => stopNavIconAnimation(item.title)}
        >
         {(() => {
          const IconComponent = item.icon as ComponentType<
           SVGProps<SVGSVGElement> & { animate?: boolean }
          >;
          const isAnimatedIcon = animatedIconTitles.has(item.title);
          const shouldAnimate = isAnimatedIcon && hoveredNavItemTitle === item.title;
          const iconKey = `${item.title}-${navIconNonces[item.title] ?? 0}`;

          return <IconComponent key={iconKey} animate={shouldAnimate} />;
         })()}
         <span>{item.title}</span>
        </Link>
       </SidebarMenuButton>
      </SidebarMenuItem>
     ))}
    </SidebarMenu>
   </SidebarGroupContent>
  </SidebarGroup>
 );
}
