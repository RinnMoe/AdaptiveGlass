Directed iOS 26.4 Simulator probe for Reduce Motion / Reduce Transparency.

simctl ui supports appearance, increase_contrast and content_size only.
Writing Accessibility defaults changed defaults read, but notifyutil still
reported ReduceMotionEnabled=0 and ReduceTransparencyEnabled=0. The sample
then launched to the Counter page. This is not a passed preference test.
