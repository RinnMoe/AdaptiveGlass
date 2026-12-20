#import <UIKit/UIKit.h>

NS_ASSUME_NONNULL_BEGIN

@interface AGGlassEffectFactory : NSObject
+ (UIVisualEffect *)makeEffect;
+ (nullable UIVisualEffect *)makeContainerEffectWithSpacing:(CGFloat)spacing;
@end

NS_ASSUME_NONNULL_END
