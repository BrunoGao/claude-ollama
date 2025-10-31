#!/usr/bin/env node
/**
 * 简化版自动化测试框架
 * 用于快速创建和运行测试用例
 */

const fs = require('fs');
const path = require('path');

class TestFramework {
    constructor() {
        this.tests = [];
        this.results = {
            passed: 0,
            failed: 0,
            total: 0,
            errors: []
        };
        this.startTime = Date.now();
    }

    // 测试用例注册
    test(name, testFunction) {
        this.tests.push({
            name,
            fn: testFunction,
            timeout: 5000 // 5秒超时
        });
    }

    // 断言方法
    assert = {
        equal: (actual, expected, message = '') => {
            if (actual !== expected) {
                throw new Error(`${message} Expected: ${expected}, Actual: ${actual}`);
            }
        },

        notEqual: (actual, expected, message = '') => {
            if (actual === expected) {
                throw new Error(`${message} Should not equal: ${expected}, Actual: ${actual}`);
            }
        },

        truthy: (value, message = '') => {
            if (!value) {
                throw new Error(`${message} Expected truthy value, got: ${value}`);
            }
        },

        falsy: (value, message = '') => {
            if (value) {
                throw new Error(`${message} Expected falsy value, got: ${value}`);
            }
        },

        throws: (fn, message = '') => {
            try {
                fn();
                throw new Error(`${message} Expected function to throw`);
            } catch (error) {
                // 正常情况，函数抛出了异常
            }
        },

        contains: (array, item, message = '') => {
            if (!array.includes(item)) {
                throw new Error(`${message} Array should contain: ${item}`);
            }
        },

        length: (array, expectedLength, message = '') => {
            if (array.length !== expectedLength) {
                throw new Error(`${message} Expected length: ${expectedLength}, Actual: ${array.length}`);
            }
        }
    };

    // 运行单个测试
    async runTest(test) {
        try {
            console.log(`🧪 ${test.name}`);

            const timeoutPromise = new Promise((_, reject) => {
                setTimeout(() => reject(new Error('Test timeout')), test.timeout);
            });

            await Promise.race([
                Promise.resolve(test.fn()),
                timeoutPromise
            ]);

            console.log(`✅ ${test.name}`);
            this.results.passed++;
        } catch (error) {
            console.log(`❌ ${test.name}`);
            console.log(`   Error: ${error.message}`);
            this.results.failed++;
            this.results.errors.push({
                test: test.name,
                error: error.message
            });
        }
        this.results.total++;
    }

    // 运行所有测试
    async run() {
        console.log('🚀 开始运行测试...\n');

        for (const test of this.tests) {
            await this.runTest(test);
        }

        this.printResults();
    }

    // 打印测试结果
    printResults() {
        const endTime = Date.now();
        const duration = endTime - this.startTime;

        console.log('\n' + '='.repeat(50));
        console.log('📊 测试结果统计');
        console.log('='.repeat(50));
        console.log(`总计: ${this.results.total} 个测试`);
        console.log(`通过: ${this.results.passed} 个 ✅`);
        console.log(`失败: ${this.results.failed} 个 ❌`);
        console.log(`耗时: ${duration}ms`);
        console.log(`成功率: ${((this.results.passed / this.results.total) * 100).toFixed(1)}%`);

        if (this.results.errors.length > 0) {
            console.log('\n❌ 失败的测试:');
            this.results.errors.forEach(error => {
                console.log(`  - ${error.test}: ${error.error}`);
            });
        }

        // 生成测试报告
        this.generateReport();
    }

    // 生成测试报告
    generateReport() {
        const report = {
            timestamp: new Date().toISOString(),
            summary: {
                total: this.results.total,
                passed: this.results.passed,
                failed: this.results.failed,
                successRate: ((this.results.passed / this.results.total) * 100).toFixed(1),
                duration: Date.now() - this.startTime
            },
            errors: this.results.errors
        };

        const reportPath = path.join(process.cwd(), 'test-report.json');
        fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
        console.log(`\n📄 测试报告已生成: ${reportPath}`);
    }
}

// 工具函数
const utils = {
    // 模拟异步操作
    delay: (ms) => new Promise(resolve => setTimeout(resolve, ms)),

    // 模拟HTTP请求
    mockFetch: (response, delay = 100) => {
        return new Promise(resolve => {
            setTimeout(() => resolve(response), delay);
        });
    },

    // 生成随机数据
    random: {
        number: (min = 0, max = 100) => Math.floor(Math.random() * (max - min + 1)) + min,
        string: (length = 10) => Math.random().toString(36).substr(2, length),
        email: () => `test${Math.random().toString(36).substr(2, 5)}@example.com`,
        phone: () => `1${Math.random().toString().substr(2, 10)}`
    },

    // 文件操作工具
    file: {
        read: (filePath) => fs.readFileSync(filePath, 'utf8'),
        write: (filePath, content) => fs.writeFileSync(filePath, content),
        exists: (filePath) => fs.existsSync(filePath),
        delete: (filePath) => {
            if (fs.existsSync(filePath)) {
                fs.unlinkSync(filePath);
            }
        }
    }
};

// 创建全局测试实例
const test = new TestFramework();

// 导出测试框架
if (require.main === module) {
    // 如果直接运行此文件，执行测试
    test.run().catch(console.error);
} else {
    // 如果被引入，导出测试实例和工具
    module.exports = { test, utils };
}

// 使用示例
if (require.main === module && process.argv.includes('--demo')) {
    console.log('📖 运行测试框架演示...\n');

    // 基础断言测试
    test.test('基础断言 - 相等', () => {
        test.assert.equal(2 + 2, 4, '加法计算错误');
    });

    test.test('基础断言 - 包含', () => {
        test.assert.contains([1, 2, 3, 4], 3, '数组包含测试');
    });

    test.test('基础断言 - 长度', () => {
        test.assert.length('hello', 5, '字符串长度测试');
    });

    // 异步测试
    test.test('异步操作测试', async () => {
        await utils.delay(100);
        test.assert.truthy(true, '异步操作完成');
    });

    // HTTP模拟测试
    test.test('HTTP请求模拟测试', async () => {
        const response = await utils.mockFetch({ status: 200, data: 'success' });
        test.assert.equal(response.status, 200, 'HTTP状态码测试');
    });

    // 错误处理测试
    test.test('错误处理测试', () => {
        test.assert.throws(() => {
            throw new Error('测试错误');
        }, '函数应该抛出错误');
    });

    // 文件操作测试
    test.test('文件操作测试', () => {
        const testFile = 'test-temp.txt';
        utils.file.write(testFile, '测试内容');
        test.assert.truthy(utils.file.exists(testFile), '文件应该存在');

        const content = utils.file.read(testFile);
        test.assert.equal(content, '测试内容', '文件内容应该正确');

        utils.file.delete(testFile);
        test.assert.falsy(utils.file.exists(testFile), '文件应该被删除');
    });

    test.run();
}