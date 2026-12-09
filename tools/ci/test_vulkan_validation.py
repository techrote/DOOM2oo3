"""Missing layer activation and adverse Vulkan messages must never pass."""
import unittest
from capture_vulkan_validation import ACTIVATION, check_log


class ValidationLogTests(unittest.TestCase):
    def test_actual_activation_is_required(self):
        with self.assertRaisesRegex(ValueError, "did not confirm"):
            check_log("VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation\nRendered successfully")
        self.assertTrue(check_log(ACTIVATION)["engine_debug_messenger"])

    def test_vuid_sync_and_engine_error_are_retained_as_failure(self):
        for message in ("VUID-VkImageMemoryBarrier-oldLayout-01197", "SYNC-HAZARD-WRITE_AFTER_READ",
                        "Validation Error: invalid resource", "[vulkan error] an old-format message without VUID"):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, "reported errors"):
                check_log(ACTIVATION + "\n" + message)


if __name__ == "__main__":
    unittest.main()
