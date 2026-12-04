"use client";
import {usePathname} from "next/navigation";
import {Toaster} from "./ui/toast";import {LoginGate} from "./login-gate";
import {VaultDataProvider} from "./vault-data";
export function AppProviders({children}:{children:React.ReactNode}){
  const path=usePathname();
  if(path==="/invitation"||path==="/partage")return <>{children}</>;
  return <LoginGate><VaultDataProvider><Toaster timeout={3500} limit={3}>{children}</Toaster></VaultDataProvider></LoginGate>;
}
