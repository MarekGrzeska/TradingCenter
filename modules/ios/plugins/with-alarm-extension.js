// Adds the alert alarm to the native project on every `expo prebuild`, which recreates ios/ from nothing: the Notification
// Service Extension that turns an alarm push into an AlarmKit alarm, the alarm's sound in the app and the extension, and the
// "Otwórz" intent in both. Sources live in native/notification-service/ and assets/sounds/.
const fs = require("fs");
const path = require("path");
const { IOSConfig, withDangerousMod, withXcodeProject } = require("expo/config-plugins");

const TARGET = "NotificationService";
const SOURCES = ["NotificationService.swift", "AlarmOpenIntent.swift"];
const SOUND = "marimba.caf";
// AlarmKit exists from iOS 26; on an older system the extension never runs and the push itself is the fallback.
const EXTENSION_DEPLOYMENT_TARGET = "26.0";

const source = (root, file) => path.join(root, "native", "notification-service", file);

function withExtensionFiles(config) {
  return withDangerousMod(config, [
    "ios",
    (c) => {
      const { projectRoot, platformProjectRoot, projectName } = c.modRequest;
      const extension = path.join(platformProjectRoot, TARGET);
      fs.mkdirSync(extension, { recursive: true });
      for (const file of SOURCES) fs.copyFileSync(source(projectRoot, file), path.join(extension, file));
      fs.copyFileSync(source(projectRoot, "Info.plist"), path.join(extension, `${TARGET}-Info.plist`));
      const sound = path.join(projectRoot, "assets", "sounds", SOUND);
      fs.copyFileSync(sound, path.join(extension, SOUND));
      fs.copyFileSync(sound, path.join(platformProjectRoot, projectName, SOUND));
      fs.copyFileSync(source(projectRoot, "AlarmOpenIntent.swift"), path.join(platformProjectRoot, projectName, "AlarmOpenIntent.swift"));
      return c;
    },
  ]);
}

function withExtensionTarget(config) {
  return withXcodeProject(config, (c) => {
    const project = c.modResults;
    const { projectName } = c.modRequest;
    if (project.pbxTargetByName(TARGET)) return c;

    IOSConfig.XcodeUtils.addResourceFileToGroup({ filepath: `${projectName}/${SOUND}`, groupName: projectName, project, isBuildFile: true });
    IOSConfig.XcodeUtils.addBuildSourceFileToGroup({ filepath: `${projectName}/AlarmOpenIntent.swift`, groupName: projectName, project });

    // `addTarget` writes into these sections and fails when a fresh Expo project has none yet.
    const objects = project.hash.project.objects;
    objects.PBXTargetDependency = objects.PBXTargetDependency || {};
    objects.PBXContainerItemProxy = objects.PBXContainerItemProxy || {};

    const group = project.addPbxGroup([...SOURCES, `${TARGET}-Info.plist`, SOUND], TARGET, TARGET);
    const root = project.getFirstProject().firstProject.mainGroup;
    project.addToPbxGroup(group.uuid, root);

    const bundleId = `${c.ios.bundleIdentifier}.${TARGET}`;
    const target = project.addTarget(TARGET, "app_extension", TARGET, bundleId);
    project.addBuildPhase(SOURCES, "PBXSourcesBuildPhase", "Sources", target.uuid);
    project.addBuildPhase([SOUND], "PBXResourcesBuildPhase", "Resources", target.uuid);
    project.addBuildPhase([], "PBXFrameworksBuildPhase", "Frameworks", target.uuid);

    const configurations = project.pbxXCBuildConfigurationSection();
    for (const key of Object.keys(configurations)) {
      const settings = configurations[key].buildSettings;
      if (!settings || settings.PRODUCT_NAME !== `"${TARGET}"`) continue;
      Object.assign(settings, {
        CODE_SIGN_STYLE: "Automatic",
        CURRENT_PROJECT_VERSION: c.ios.buildNumber ?? "1",
        DEVELOPMENT_TEAM: c.ios.appleTeamId ?? process.env.APPLE_TEAM_ID ?? "",
        IPHONEOS_DEPLOYMENT_TARGET: EXTENSION_DEPLOYMENT_TARGET,
        MARKETING_VERSION: c.version ?? "0.1.0",
        SWIFT_VERSION: "5.0",
        TARGETED_DEVICE_FAMILY: '"1"',
      });
    }
    return c;
  });
}

module.exports = (config) => withExtensionTarget(withExtensionFiles(config));
