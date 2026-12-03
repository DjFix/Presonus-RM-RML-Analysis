# Finite attribution successor for the existing DAW8 scope. No production CPP.
add_library(PlanFinalRetainedDawExactEntryObjects OBJECT
  "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_retained_daw/ExactEntryReplay.cpp")
target_link_libraries(PlanFinalRetainedDawExactEntryObjects PRIVATE presonus_cs18_components)
target_compile_features(PlanFinalRetainedDawExactEntryObjects PRIVATE cxx_std_17)
target_compile_options(PlanFinalRetainedDawExactEntryObjects PRIVATE
  -O0 -UNDEBUG -Ulinux -Wno-multichar -fno-lto -ffunction-sections -fdata-sections)
add_executable(PlanFinalRetainedDawExactEntryReplay
  $<TARGET_OBJECTS:PlanFinalRetainedDawExactEntryObjects>)
target_link_libraries(PlanFinalRetainedDawExactEntryReplay PRIVATE presonus_cs18_components)
target_link_options(PlanFinalRetainedDawExactEntryReplay PRIVATE -fno-lto -Wl,--gc-sections)
add_test(NAME PlanFinalRetainedDawExactEntry COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" "-B"
  "uc-library/tests/recovery/plan_final_retained_daw/exact_entry.py"
  --executable "$<TARGET_FILE:PlanFinalRetainedDawExactEntryReplay>"
  --object "$<TARGET_OBJECTS:PlanFinalRetainedDawExactEntryObjects>"
  --fixtures "uc-library/tests/recovery/plan_final_retained_daw/fixtures.json"
  --fixture-sha256 "a64a22426bdfd477e88e209be785587763b869e33f6c445ae265e77fe1921c4e")
set_tests_properties(PlanFinalRetainedDawExactEntry PROPERTIES
  WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)
