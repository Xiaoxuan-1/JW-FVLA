IMAGE_FACTOR=4 MAX_PIXELS=52112 NPROC_PER_NODE=4 CUDA_VISIBLE_DEVICES=0,1,2,3 swift sft \
--model Qwen/Qwen3.5-9B \
--dataset /data/shaomf/JW-FVLA/dataset/solar_flare_dataset_png_Lat60_Lon60_Th1000_C1.0_1hr_train_aug.jsonl \
--output_dir /data/shaomf/JW-FVLA/output/Qwen3.5-9B \
--tuner_type lora \
--target_modules all-linear \
--freeze_vit true \
--freeze_aligner true \
--per_device_train_batch_size 1 \
--per_device_eval_batch_size 1 \
--gradient_accumulation_steps 4 \
--num_train_epochs 1 \
--save_total_limit -1 \
--eval_steps 20 \
--save_steps 20 \
--logging_steps 5 \
--lora_rank 32 \
--lora_alpha 64 \
--max_length 3600 \
--lora_dropout 0.1 \
--weight_decay 0.1 \
--lr_scheduler_type cosine \
--warmup_ratio "0.05" \
--max_grad_norm 1.0











# python -c "
# file_path = '/opt/anaconda3/envs/JW-FVLA/lib/python3.12/site-packages/swift/callbacks/activation_cpu_offload.py'
# with open(file_path, 'r') as f:
#     code = f.read()
# code = code.replace('from torch.distributed.fsdp import FSDPModule as FSDP2', 'FSDP2 = type(\"FSDPModule\", (), {})')
# with open(file_path, 'w') as f:
#     f.write(code)
# print('✅ Swift 源码 Bug 屏蔽成功！')
"

# --gradient_checkpointing true \