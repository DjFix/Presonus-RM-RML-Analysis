add_executable(preset_component_identity Replay.cpp)
target_link_libraries(preset_component_identity PRIVATE presonus::rm_components)
target_link_options(preset_component_identity PRIVATE -Wl,--wrap=_ZN4Core8Portable9ComponentD2Ev)
target_compile_options(preset_component_identity PRIVATE -UNDEBUG -fno-rtti -Ulinux)
add_test(NAME preset_component_identity
 COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/check.py"
 --exe "$<TARGET_FILE:preset_component_identity>")
set_tests_properties(preset_component_identity PROPERTIES
 WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}/.." TIMEOUT 180)
