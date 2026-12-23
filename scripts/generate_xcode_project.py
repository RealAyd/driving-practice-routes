#!/usr/bin/env python3
"""Generate the small pilot Xcode project without installing a project generator."""
import hashlib
import json
from pathlib import Path
import plistlib
import shutil

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / "ios"
APP_NAME = json.loads((ROOT / "product.json").read_text())["name"]
# Distribution uses only an owner-supplied icon, never another product's branding.
icon_source = IOS / "RoutesPilot/Resources/AppIcon.png"
asset_catalog = IOS / "RoutesPilot/Assets.xcassets"
if icon_source.exists():
    icon_set = asset_catalog / "AppIcon.appiconset"
    icon_set.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(icon_source, icon_set / "AppIcon.png")
    (asset_catalog / "Contents.json").write_text(json.dumps({"info": {"author": "xcode", "version": 1}}))
    (icon_set / "Contents.json").write_text(json.dumps({"images": [
        {"idiom": "universal", "platform": "ios", "size": "1024x1024", "filename": "AppIcon.png"}
    ], "info": {"author": "xcode", "version": 1}}))
(IOS / "RoutesPilot/AppIdentity.swift").write_text(
    "// Generated from product.json.\nimport Foundation\n\nenum AppIdentity {\n    static let displayName = "
    + json.dumps(APP_NAME) + "\n}\n"
)
PROJECT = IOS / "RoutesPilot.xcodeproj"
objects = {}

def ident(label):
    return hashlib.sha1(label.encode()).hexdigest()[:24].upper()

def add(label, isa, **values):
    key = ident(label)
    objects[key] = {"isa": isa, **values}
    return key

def encode(value, indent=0):
    if isinstance(value, dict):
        return "{\n" + "".join("\t" * (indent + 1) + json.dumps(k) + " = " + encode(v, indent + 1) + ";\n" for k, v in value.items()) + "\t" * indent + "}"
    if isinstance(value, list):
        return "(" + ", ".join(encode(v, indent) for v in value) + ")"
    if isinstance(value, int):
        return str(value)
    return json.dumps(value)

source_refs, source_builds = [], []
for path in sorted((IOS / "RoutesPilot").glob("*.swift")):
    ref = add("file:" + path.name, "PBXFileReference", lastKnownFileType="sourcecode.swift", path="RoutesPilot/" + path.name, sourceTree="<group>")
    source_refs.append(ref)
    source_builds.append(add("source:" + path.name, "PBXBuildFile", fileRef=ref))
# Route seeds and the catalogue. The original seed keeps its identifiers.
resource_refs, resource_builds = [], []
for path in sorted((IOS / "RoutesPilot/Resources").glob("*.json")):
    label = "seed" if path.name == "brentwood-pilot.json" else "resource:" + path.name
    ref = add(label, "PBXFileReference", lastKnownFileType="text.json", path="RoutesPilot/Resources/" + path.name, sourceTree="<group>")
    resource_refs.append(ref)
    resource_builds.append(add(label + "-build" if label == "seed" else label + ":build", "PBXBuildFile", fileRef=ref))
if asset_catalog.exists():
    catalog_ref = add("assets", "PBXFileReference", lastKnownFileType="folder.assetcatalog", path="RoutesPilot/Assets.xcassets", sourceTree="<group>")
    source_refs.append(catalog_ref)
    resource_builds.append(add("assets-build", "PBXBuildFile", fileRef=catalog_ref))
info_ref = add("info", "PBXFileReference", lastKnownFileType="text.plist.xml", path="RoutesPilot/Info.plist", sourceTree="<group>")
# Sign in with Apple. The App ID capability and a profile that includes it are
# prepared by scripts/testflight_signing.py before the release archive.
entitlements_ref = add("entitlements", "PBXFileReference", lastKnownFileType="text.plist.entitlements", path="RoutesPilot/RoutesPilot.entitlements", sourceTree="<group>")
config_ref = add("config", "PBXFileReference", lastKnownFileType="text.xcconfig", path="Config.xcconfig", sourceTree="<group>")
product_ref = add("app-product", "PBXFileReference", explicitFileType="wrapper.application", includeInIndex=0, path="RoutesPilot.app", sourceTree="BUILT_PRODUCTS_DIR")
products = add("products", "PBXGroup", children=[product_ref], name="Products", sourceTree="<group>")
main_group = add("main", "PBXGroup", children=source_refs + resource_refs + [info_ref, entitlements_ref, config_ref, products], sourceTree="<group>")
nav_package = add("mapbox-nav", "XCRemoteSwiftPackageReference", repositoryURL="https://github.com/mapbox/mapbox-navigation-ios.git", requirement={"kind": "exactVersion", "version": "3.27.3"})
maps_package = add("mapbox-maps", "XCRemoteSwiftPackageReference", repositoryURL="https://github.com/mapbox/mapbox-maps-ios.git", requirement={"kind": "exactVersion", "version": "11.27.3"})
google_package = add("google-signin", "XCRemoteSwiftPackageReference", repositoryURL="https://github.com/google/GoogleSignIn-iOS.git", requirement={"kind": "exactVersion", "version": "10.1.0"})
core_package = add("route-core", "XCLocalSwiftPackageReference", relativePath="../Core")
deps, frameworks = [], []
for name, package in [("MapboxNavigationCore", nav_package), ("MapboxDirections", nav_package), ("MapboxMaps", maps_package),
                      ("GoogleSignIn", google_package), ("GoogleSignInSwift", google_package), ("RouteCore", core_package)]:
    fields = {"productName": name}
    if package != core_package:
        fields["package"] = package
    dep = add("dependency:" + name, "XCSwiftPackageProductDependency", **fields)
    deps.append(dep)
    frameworks.append(add("framework:" + name, "PBXBuildFile", productRef=dep))
sources = add("sources", "PBXSourcesBuildPhase", buildActionMask=2147483647, files=source_builds, runOnlyForDeploymentPostprocessing=0)
resources = add("resources", "PBXResourcesBuildPhase", buildActionMask=2147483647, files=resource_builds, runOnlyForDeploymentPostprocessing=0)
framework_phase = add("frameworks", "PBXFrameworksBuildPhase", buildActionMask=2147483647, files=frameworks, runOnlyForDeploymentPostprocessing=0)
project_configs, target_configs = [], []
for name in ["Debug", "Release"]:
    project_configs.append(add("project-config:" + name, "XCBuildConfiguration", name=name, buildSettings={
        "IPHONEOS_DEPLOYMENT_TARGET": "16.0", "SWIFT_VERSION": "5.0", "SDKROOT": "iphoneos",
        "CLANG_ENABLE_MODULES": "YES", "SWIFT_OPTIMIZATION_LEVEL": "-Onone" if name == "Debug" else "-O",
        "SWIFT_ACTIVE_COMPILATION_CONDITIONS": "DEBUG" if name == "Debug" else "",
        "DEBUG_INFORMATION_FORMAT": "dwarf" if name == "Debug" else "dwarf-with-dsym"}))
    target_configs.append(add("target-config:" + name, "XCBuildConfiguration", name=name, baseConfigurationReference=config_ref, buildSettings={
        "PRODUCT_NAME": "$(TARGET_NAME)", "INFOPLIST_FILE": "RoutesPilot/Info.plist", "GENERATE_INFOPLIST_FILE": "NO",
        "CODE_SIGN_ENTITLEMENTS": "RoutesPilot/RoutesPilot.entitlements",
        "TARGETED_DEVICE_FAMILY": "1", "SUPPORTED_PLATFORMS": "iphoneos iphonesimulator", "SUPPORTS_MACCATALYST": "NO",
        "LD_RUNPATH_SEARCH_PATHS": ["$(inherited)", "@executable_path/Frameworks"], "ENABLE_USER_SCRIPT_SANDBOXING": "YES",
        **({"ASSETCATALOG_COMPILER_APPICON_NAME": "AppIcon"} if asset_catalog.exists() else {})}))
project_list = add("project-configs", "XCConfigurationList", buildConfigurations=project_configs, defaultConfigurationIsVisible=0, defaultConfigurationName="Release")
target_list = add("target-configs", "XCConfigurationList", buildConfigurations=target_configs, defaultConfigurationIsVisible=0, defaultConfigurationName="Release")
target = add("target", "PBXNativeTarget", name="RoutesPilot", productName="RoutesPilot", productType="com.apple.product-type.application", productReference=product_ref,
             buildConfigurationList=target_list, buildPhases=[sources, framework_phase, resources], buildRules=[], dependencies=[], packageProductDependencies=deps)
project = add("project", "PBXProject", attributes={"LastUpgradeCheck": "1600"}, buildConfigurationList=project_list, compatibilityVersion="Xcode 14.0", developmentRegion="en", hasScannedForEncodings=0,
              knownRegions=["en", "Base"], mainGroup=main_group, productRefGroup=products, projectDirPath="", projectRoot="", targets=[target], packageReferences=[nav_package, maps_package, google_package, core_package])
PROJECT.mkdir(parents=True, exist_ok=True)
root = {"archiveVersion": 1, "classes": {}, "objectVersion": 56, "objects": objects, "rootObject": project}
(PROJECT / "project.pbxproj").write_text("// !$*UTF8*$!\n" + encode(root) + "\n")
schemes = PROJECT / "xcshareddata/xcschemes"
schemes.mkdir(parents=True, exist_ok=True)
buildable = f'<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{target}" BuildableName="RoutesPilot.app" BlueprintName="RoutesPilot" ReferencedContainer="container:RoutesPilot.xcodeproj"/>'
(schemes / "RoutesPilot.xcscheme").write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="1600" version="1.3">
  <BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries><BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="YES" buildForArchiving="YES" buildForAnalyzing="YES">{buildable}</BuildActionEntry></BuildActionEntries></BuildAction>
  <TestAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv="YES"/>
  <LaunchAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" launchStyle="0" useCustomWorkingDirectory="NO" ignoresPersistentStateOnLaunch="NO" debugDocumentVersioning="YES" debugServiceExtension="internal" allowLocationSimulation="YES"><BuildableProductRunnable runnableDebuggingMode="0">{buildable}</BuildableProductRunnable></LaunchAction>
  <ProfileAction buildConfiguration="Release" shouldUseLaunchSchemeArgsEnv="YES" savedToolIdentifier="" useCustomWorkingDirectory="NO" debugDocumentVersioning="YES"><BuildableProductRunnable runnableDebuggingMode="0">{buildable}</BuildableProductRunnable></ProfileAction>
  <AnalyzeAction buildConfiguration="Debug"/>
  <ArchiveAction buildConfiguration="Release" revealArchiveInOrganizer="YES"/>
</Scheme>
''')
info = {
    "CFBundleDevelopmentRegion": "en", "CFBundleDisplayName": APP_NAME, "CFBundleExecutable": "$(EXECUTABLE_NAME)",
    "CFBundleIdentifier": "$(PRODUCT_BUNDLE_IDENTIFIER)", "CFBundleInfoDictionaryVersion": "6.0", "CFBundleName": "$(PRODUCT_NAME)",
    "CFBundlePackageType": "APPL", "CFBundleShortVersionString": "0.1.0", "CFBundleVersion": "1",
    "LSRequiresIPhoneOS": True, "UILaunchScreen": {},
    "NSLocationWhenInUseUsageDescription": "Shows your position and sends location to Mapbox to guide you along your practice route, including when the screen is locked.",
    "UIBackgroundModes": ["audio", "location"],
    # Public (pk.) Mapbox token injected at build time from the CI secret; empty otherwise.
    "RoutesMapboxPublicToken": "$(MAPBOX_PUBLIC_TOKEN)",
    # Google Sign-In: the public iOS OAuth client ID and its reversed form as the
    # callback URL scheme, both from ios/Config.xcconfig.
    "GIDClientID": "$(GOOGLE_IOS_CLIENT_ID)",
    "CFBundleURLTypes": [{"CFBundleURLName": "google-sign-in", "CFBundleURLSchemes": ["$(GOOGLE_IOS_REVERSED_CLIENT_ID)"]}],
    "UISupportedInterfaceOrientations": ["UIInterfaceOrientationPortrait", "UIInterfaceOrientationLandscapeLeft", "UIInterfaceOrientationLandscapeRight"],
}
(IOS / "RoutesPilot/Info.plist").write_bytes(plistlib.dumps(info, sort_keys=False))
(IOS / "RoutesPilot/RoutesPilot.entitlements").write_bytes(plistlib.dumps(
    {"com.apple.developer.applesignin": ["Default"]}, sort_keys=False))
print("Generated ios/RoutesPilot.xcodeproj and Info.plist")
