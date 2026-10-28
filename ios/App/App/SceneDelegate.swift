import UIKit
import Capacitor

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }

        window = UIWindow(windowScene: windowScene)
        window?.rootViewController = VoxarcBridgeViewController()
        window?.makeKeyAndVisible()

        SceneDelegateProxy.shared.scene(scene, willConnectTo: session, options: connectionOptions)

        // Cold launch from a home-screen quick action or a Spotlight result.
        if let shortcutItem = connectionOptions.shortcutItem {
            VoxarcRouter.shared.handle(shortcutItem: shortcutItem)
        }
        for userActivity in connectionOptions.userActivities {
            VoxarcRouter.shared.handle(userActivity: userActivity)
        }
    }

    func windowScene(_ windowScene: UIWindowScene, performActionFor shortcutItem: UIApplicationShortcutItem, completionHandler: @escaping (Bool) -> Void) {
        completionHandler(VoxarcRouter.shared.handle(shortcutItem: shortcutItem))
    }

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
        SceneDelegateProxy.shared.scene(scene, openURLContexts: URLContexts)
    }

    func scene(_ scene: UIScene, continue userActivity: NSUserActivity) {
        if VoxarcRouter.shared.handle(userActivity: userActivity) {
            return
        }
        SceneDelegateProxy.shared.scene(scene, continue: userActivity)
    }
}
